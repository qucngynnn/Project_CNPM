from odoo import _, api, fields, models
from odoo.exceptions import UserError


class StockPickingMF02(models.Model):
    """WHS-MF-02 / WHS-RQ-CORE-02: Two-step reservation and dispatch.

    - Uses native Odoo ORM/actions (`action_assign`, `button_validate`).
    - Never modifies `stock.quant` via raw SQL.
    - Uses row-level `SELECT ... FOR UPDATE` on `stock_quant` during reserve/dispatch
      to serialize concurrent requests for the same product & location.
    - Enforces idempotency on repeated dispatch requests via `erp_mf02_idempotency_key`.
    """

    _inherit = "stock.picking"

    erp_mf02_idempotency_key = fields.Char(
        string="MF-02 Idempotency Key",
        copy=False,
        index=True,
        help="Khóa nghiệp vụ chống đặt giữ/xuất hàng trùng lặp.",
    )
    erp_mf02_version = fields.Integer(
        string="MF-02 Version",
        default=1,
        copy=False,
        readonly=True,
        help="Phiên bản lạc quan để tránh ghi đè đồng thời.",
    )
    erp_mf02_reserved_at = fields.Datetime(
        string="MF-02 Thời điểm đặt giữ",
        copy=False,
        readonly=True,
    )
    erp_mf02_reserved_by_id = fields.Many2one(
        comodel_name="res.users",
        string="MF-02 Người đặt giữ",
        copy=False,
        readonly=True,
    )
    erp_mf02_dispatched_at = fields.Datetime(
        string="MF-02 Thời điểm xuất",
        copy=False,
        readonly=True,
    )
    erp_mf02_dispatched_by_id = fields.Many2one(
        comodel_name="res.users",
        string="MF-02 Người xuất",
        copy=False,
        readonly=True,
    )
    erp_mf02_stage = fields.Selection(
        selection=[
            ("draft", "Chưa đặt giữ"),
            ("reserved", "Đã đặt giữ"),
            ("dispatched", "Đã xuất"),
        ],
        string="MF-02 Trạng thái",
        compute="_compute_erp_mf02_stage",
        store=True,
    )

    _erp_mf02_idempotency_key_uniq = models.Constraint(
        "UNIQUE (erp_mf02_idempotency_key)",
        "Mã idempotency MF-02 đã tồn tại trên một phiếu kho khác.",
    )

    @api.depends("state", "erp_mf02_reserved_at", "erp_mf02_dispatched_at")
    def _compute_erp_mf02_stage(self):
        for picking in self:
            if picking.state == "done" or picking.erp_mf02_dispatched_at:
                picking.erp_mf02_stage = "dispatched"
            elif picking.erp_mf02_reserved_at:
                picking.erp_mf02_stage = "reserved"
            else:
                picking.erp_mf02_stage = "draft"

    def _mf02_check_version(self, expected_version):
        self.ensure_one()
        if expected_version is not None and self.erp_mf02_version != expected_version:
            raise UserError(
                _(
                    "Xung đột phiên bản trên phiếu %(name)s "
                    "(mong đợi v%(expected)s, hiện tại v%(actual)s). "
                    "Vui lòng tải lại dữ liệu trước khi thử lại.",
                    name=self.name,
                    expected=expected_version,
                    actual=self.erp_mf02_version,
                )
            )

    def _mf02_lock_quants(self):
        """Acquire row-level locks on relevant internal stock_quant rows.

        Read-only lock (SELECT ... FOR UPDATE) prevents concurrent over-reservation
        without ever bypassing the ORM to mutate balances.
        """
        self.ensure_one()
        product_ids = self.move_ids.mapped("product_id").ids
        location_ids = (
            self.location_id
            | self.move_ids.mapped("location_id")
        ).ids
        if not product_ids or not location_ids:
            return
        self.env.cr.execute(
            """
            SELECT id
            FROM stock_quant
            WHERE product_id IN %s
              AND location_id IN %s
            ORDER BY id
            FOR UPDATE
            """,
            (tuple(product_ids), tuple(location_ids)),
        )

    def _mf02_check_no_over_reservation(self):
        """Verify WHS-AC-02: valid reserved quantity never exceeds on-hand quantity."""
        self.ensure_one()
        product_ids = self.move_ids.mapped("product_id").ids
        if not product_ids:
            return
        quants = self.env["stock.quant"].search(
            [
                ("product_id", "in", product_ids),
                ("location_id", "child_of", self.location_id.id),
                ("location_id.usage", "=", "internal"),
            ]
        )
        for quant in quants:
            if quant.reserved_quantity > max(quant.quantity, 0.0) + 1e-6:
                raise UserError(
                    _(
                        "Tổng đặt giữ (%(reserved)s) vượt quá tồn thực tế (%(on_hand)s) "
                        "cho sản phẩm %(product)s tại vị trí %(location)s.",
                        reserved=quant.reserved_quantity,
                        on_hand=quant.quantity,
                        product=quant.product_id.display_name,
                        location=quant.location_id.display_name,
                    )
                )

    def action_mf02_reserve(self, expected_version=None):
        """MF-02 Step 1: Reserve available stock atomically without overselling."""
        results = []
        for picking in self:
            if picking.picking_type_code not in ("outgoing", "internal"):
                raise UserError(
                    _("MF-02 chỉ áp dụng cho phiếu xuất kho hoặc điều chuyển nội bộ.")
                )
            if picking.state in ("done", "cancel"):
                raise UserError(
                    _(
                        "Không thể đặt giữ phiếu %(name)s ở trạng thái %(state)s.",
                        name=picking.name,
                        state=picking.state,
                    )
                )
            picking._mf02_check_version(expected_version)

            if picking.state == "draft":
                picking.action_confirm()

            picking._mf02_lock_quants()
            picking.action_assign()
            picking._mf02_check_no_over_reservation()

            now = fields.Datetime.now()
            picking.write(
                {
                    "erp_mf02_reserved_at": now,
                    "erp_mf02_reserved_by_id": self.env.user.id,
                    "erp_mf02_version": picking.erp_mf02_version + 1,
                }
            )
            results.append(
                {
                    "picking_id": picking.id,
                    "name": picking.name,
                    "state": picking.state,
                    "mf02_stage": picking.erp_mf02_stage,
                    "version": picking.erp_mf02_version,
                    "reserved_qty": sum(picking.move_line_ids.mapped("quantity")),
                }
            )
        return results if len(results) != 1 else results[0]

    def action_mf02_dispatch(self, idempotency_key=None, expected_version=None):
        """MF-02 Step 2: Validate/dispatch reserved stock idempotently."""
        results = []
        for picking in self:
            if picking.picking_type_code not in ("outgoing", "internal"):
                raise UserError(
                    _("MF-02 chỉ áp dụng cho phiếu xuất kho hoặc điều chuyển nội bộ.")
                )

            key = idempotency_key or picking.erp_mf02_idempotency_key
            if picking.state == "done":
                if key and picking.erp_mf02_idempotency_key == key:
                    results.append(
                        {
                            "picking_id": picking.id,
                            "name": picking.name,
                            "state": picking.state,
                            "mf02_stage": picking.erp_mf02_stage,
                            "version": picking.erp_mf02_version,
                            "already_dispatched": True,
                        }
                    )
                    continue
                raise UserError(
                    _(
                        "Phiếu %(name)s đã hoàn tất trước đó và không thể xuất trùng.",
                        name=picking.name,
                    )
                )

            if picking.state == "cancel":
                raise UserError(
                    _("Không thể xuất kho phiếu %(name)s đã bị hủy.", name=picking.name)
                )

            if not picking.erp_mf02_reserved_at:
                raise UserError(
                    _(
                        "Phiếu %(name)s chưa thực hiện bước Đặt giữ (MF-02 Bước 1). "
                        "Vui lòng đặt giữ trước khi xuất hàng.",
                        name=picking.name,
                    )
                )

            picking._mf02_check_version(expected_version)
            picking._mf02_lock_quants()

            reserved_qty = sum(picking.move_line_ids.mapped("quantity"))
            if reserved_qty <= 0:
                raise UserError(
                    _(
                        "Phiếu %(name)s không có số lượng đã đặt giữ để xuất.",
                        name=picking.name,
                    )
                )

            picking.button_validate()
            vals = {
                "erp_mf02_dispatched_at": fields.Datetime.now(),
                "erp_mf02_dispatched_by_id": self.env.user.id,
                "erp_mf02_version": picking.erp_mf02_version + 1,
            }
            if key and not picking.erp_mf02_idempotency_key:
                vals["erp_mf02_idempotency_key"] = key
            picking.write(vals)

            results.append(
                {
                    "picking_id": picking.id,
                    "name": picking.name,
                    "state": picking.state,
                    "mf02_stage": picking.erp_mf02_stage,
                    "version": picking.erp_mf02_version,
                    "already_dispatched": False,
                    "dispatched_qty": reserved_qty,
                }
            )
        return results if len(results) != 1 else results[0]

    def button_mf02_reserve(self):
        self.action_mf02_reserve()
        return True

    def button_mf02_dispatch(self):
        self.action_mf02_dispatch()
        return True
