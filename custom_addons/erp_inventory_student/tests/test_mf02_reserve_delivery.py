from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestMF02ReserveDelivery(TransactionCase):
    """Verify WHS-MF-02 / WHS-RQ-CORE-02 / WHS-AC-02 contracts."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.warehouse = cls.env["stock.warehouse"].search([], limit=1)
        cls.stock_location = cls.warehouse.lot_stock_id
        cls.customer_location = cls.env.ref("stock.stock_location_customers")
        cls.supplier_location = cls.env.ref("stock.stock_location_suppliers")
        cls.picking_type_in = cls.warehouse.in_type_id
        cls.picking_type_out = cls.warehouse.out_type_id

        cls.product = cls.env["product.product"].create(
            {
                "name": "MF-02 Test Product",
                "default_code": "MF02-SKU-01",
                "is_storable": True,
            }
        )

    def _receive_stock(self, qty):
        picking = self.env["stock.picking"].create(
            {
                "picking_type_id": self.picking_type_in.id,
                "location_id": self.supplier_location.id,
                "location_dest_id": self.stock_location.id,
            }
        )
        self.env["stock.move"].create(
            {
                "product_id": self.product.id,
                "product_uom_qty": qty,
                "quantity": qty,
                "product_uom": self.product.uom_id.id,
                "location_id": self.supplier_location.id,
                "location_dest_id": self.stock_location.id,
                "picking_id": picking.id,
            }
        )
        picking.action_confirm()
        picking.button_validate()
        return picking

    def _create_outgoing(self, qty, idempotency_key=False):
        picking = self.env["stock.picking"].create(
            {
                "picking_type_id": self.picking_type_out.id,
                "location_id": self.stock_location.id,
                "location_dest_id": self.customer_location.id,
                "erp_mf02_idempotency_key": idempotency_key,
            }
        )
        self.env["stock.move"].create(
            {
                "product_id": self.product.id,
                "product_uom_qty": qty,
                "product_uom": self.product.uom_id.id,
                "location_id": self.stock_location.id,
                "location_dest_id": self.customer_location.id,
                "picking_id": picking.id,
            }
        )
        return picking

    def _stock_totals(self):
        quants = self.env["stock.quant"].search(
            [
                ("product_id", "=", self.product.id),
                ("location_id", "=", self.stock_location.id),
            ]
        )
        return (
            sum(quants.mapped("quantity")),
            sum(quants.mapped("reserved_quantity")),
        )

    def test_01_two_step_reserve_and_dispatch_happy_path(self):
        self._receive_stock(5.0)
        picking = self._create_outgoing(4.0, idempotency_key="MF02-HAPPY-01")

        # Step 1: Reserve
        res = picking.action_mf02_reserve(expected_version=1)
        self.assertEqual(res["mf02_stage"], "reserved")
        self.assertEqual(res["reserved_qty"], 4.0)
        on_hand, reserved = self._stock_totals()
        self.assertEqual(on_hand, 5.0)
        self.assertEqual(reserved, 4.0)

        # Step 2: Dispatch
        disp = picking.action_mf02_dispatch(
            idempotency_key="MF02-HAPPY-01",
            expected_version=2,
        )
        self.assertEqual(disp["mf02_stage"], "dispatched")
        self.assertFalse(disp["already_dispatched"])
        self.assertEqual(picking.state, "done")
        on_hand, reserved = self._stock_totals()
        self.assertEqual(on_hand, 1.0)
        self.assertEqual(reserved, 0.0)

    def test_02_dispatch_requires_reserve_first(self):
        self._receive_stock(5.0)
        picking = self._create_outgoing(2.0)
        picking.action_confirm()

        with self.assertRaises(UserError):
            picking.action_mf02_dispatch(idempotency_key="MF02-NO-RESERVE")

    def test_03_two_orders_cannot_oversell_last_five_units(self):
        """WHS-AC-02: Two orders competing for 5 units reserve at most 5 total."""
        self._receive_stock(5.0)
        p1 = self._create_outgoing(3.0)
        p2 = self._create_outgoing(4.0)

        r1 = p1.action_mf02_reserve()
        r2 = p2.action_mf02_reserve()

        self.assertEqual(r1["reserved_qty"], 3.0)
        self.assertEqual(r2["reserved_qty"], 2.0)
        on_hand, reserved = self._stock_totals()
        self.assertEqual(on_hand, 5.0)
        self.assertLessEqual(reserved, 5.0)
        self.assertEqual(reserved, 5.0)

    def test_04_duplicate_dispatch_is_idempotent(self):
        """Repeated dispatch with the same idempotency key does not deduct twice."""
        self._receive_stock(5.0)
        picking = self._create_outgoing(3.0, idempotency_key="MF02-IDEMP-01")
        picking.action_mf02_reserve()
        picking.action_mf02_dispatch(idempotency_key="MF02-IDEMP-01")

        on_hand_before, reserved_before = self._stock_totals()
        self.assertEqual(on_hand_before, 2.0)
        self.assertEqual(reserved_before, 0.0)

        # Retry dispatch with same idempotency key
        retry = picking.action_mf02_dispatch(idempotency_key="MF02-IDEMP-01")
        self.assertTrue(retry["already_dispatched"])

        on_hand_after, reserved_after = self._stock_totals()
        self.assertEqual(on_hand_after, 2.0)
        self.assertEqual(reserved_after, 0.0)

    def test_05_optimistic_version_conflict_rejected(self):
        self._receive_stock(5.0)
        picking = self._create_outgoing(2.0)

        with self.assertRaises(UserError):
            picking.action_mf02_reserve(expected_version=999)
