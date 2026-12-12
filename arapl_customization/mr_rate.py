import frappe


@frappe.whitelist()
def get_mr_item_rates(mr_items: str | list) -> dict:
	"""Return {material_request_item: {"rate", "uom"}} for the given Material Request Item names.

	Used by the Purchase Order form to keep the Material Request rate on
	MR-linked rows instead of the Buying Price List rate.
	"""
	mr_items = frappe.parse_json(mr_items) or []
	if not mr_items:
		return {}

	rows = frappe.get_all(
		"Material Request Item",
		filters={"name": ["in", mr_items], "docstatus": 1},
		fields=["name", "parent", "rate", "uom"],
	)

	out = {}
	for row in rows:
		if row.rate and frappe.has_permission("Material Request", "read", row.parent):
			out[row.name] = {"rate": row.rate, "uom": row.uom}
	return out
