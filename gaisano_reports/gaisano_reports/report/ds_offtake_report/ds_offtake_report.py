# Copyright (c) 2026, Gaisano IT and contributors
# For license information, please see license.txt

import frappe, datetime
from gaisano_reports.dbutils import get_clickhouse_client


def execute(filters=None):
	columns, data = [], []

	report_type = filters.get("report_type")
	from_date = datetime.datetime.strptime(filters.get('from_date'),"%Y-%m-%d")
	to_date = datetime.datetime.strptime(filters.get('to_date'),"%Y-%m-%d")
	branch = filters.get("branch")
	business_unit = filters.get("business_unit")
	division = filters.get("division") if filters.get("division") is not None else ""
	department = filters.get("department") if filters.get("department") is not None else ""
	section = filters.get("section") if filters.get("section") is not None else ""
	category = filters.get("category") if filters.get("category") is not None else ""

	supplier = filters.get("supplier")

	if not branch:
		frappe.throw("Please select Branch/es!")

	get_data = get_data_3months if report_type == "Past 90 Days" else get_data_total
	for branch_name in branch:
		rows = get_data(from_date, to_date, branch_name, business_unit, supplier, division, department, section, category)
		for row in rows:
			row["branch"] = branch_name
		data.extend(rows)

	columns = get_columns(report_type, from_date, to_date)
	if len(branch) > 1:
		data.sort(key=lambda x: tuple(str(x[k] or "") for k in ("division", "department", "section", "category", "item_name", "barcode", "branch")))
		columns.insert(4, {"label": "Branch", "fieldname": "branch", "fieldtype": "Data", "width": 150})

	return columns, data

def get_columns(report_type, from_date, to_date):
	columns = []
	if report_type == "Total Only":
		columns = [
			{"label": "Division", "fieldname": "division", "fieldtype": "Data", "options": "Item Division", "width": 150},
			{"label": "Department", "fieldname": "department", "fieldtype": "Data", "options": "Item Department", "width": 150},
			{"label": "Section", "fieldname": "section", "fieldtype": "Data", "options": "Item Section", "width": 150},
			{"label": "Category", "fieldname": "category", "fieldtype": "Data", "options": "Item Category", "width": 150},
			{"label": "Item Name", "fieldname": "item_name", "fieldtype": "Data", "width": 250},
			{"label": "Barcode", "fieldname": "barcode", "fieldtype": "Data", "width": 200},
			{"label": "UOM", "fieldname": "uom", "fieldtype": "Data", "width": 60},
			{"label": "Case Pack", "fieldname": "content_qty", "fieldtype": "Data", "width": 80},
			{"label": "Total Offtake", "fieldname": "total_offtake", "fieldtype": "Float", "precision":2, "width": 120},
			{"label": "Ave. Daily Offtake", "fieldname": "ave_daily_offtake", "fieldtype": "Float", "precision":2, "width": 120},
			{"label": "Total Offtake (Case)", "fieldname": "total_offtake_case", "fieldtype": "Float", "precision":2, "width": 120},
			{"label": "Ave. Daily Offtake (Case)", "fieldname": "ave_daily_offtake_case", "fieldtype": "Float", "precision":2, "width": 120}
		]
	elif report_type == "Past 90 Days":
		m1 = str(from_date.date()) + " to " + str((from_date + datetime.timedelta(days=29)).date())
		m2 = str((from_date + datetime.timedelta(days=30)).date()) + " to " + str((from_date + datetime.timedelta(days=59)).date())
		m3 = str((from_date + datetime.timedelta(days=60)).date()) + " to " + str((from_date + datetime.timedelta(days=90)).date())
		columns = [
			{"label": "Division", "fieldname": "division", "fieldtype": "Data", "options": "Item Division", "width": 150},
			{"label": "Department", "fieldname": "department", "fieldtype": "Data", "options": "Item Department", "width": 150},
			{"label": "Section", "fieldname": "section", "fieldtype": "Data", "options": "Item Section", "width": 150},
			{"label": "Category", "fieldname": "category", "fieldtype": "Data", "options": "Item Category", "width": 150},
			{"label": "Item Name", "fieldname": "item_name", "fieldtype": "Data", "width": 250},
			{"label": "Barcode", "fieldname": "barcode", "fieldtype": "Data", "width": 200},
			{"label": "UOM", "fieldname": "uom", "fieldtype": "Data", "width": 60},
			{"label": "Case Pack", "fieldname": "content_qty", "fieldtype": "Data", "width": 80},
			{"label": m1, "fieldname": "m1", "fieldtype": "Float", "precision":2, "width": 120},
			{"label": m2, "fieldname": "m2", "fieldtype": "Float", "precision":2, "width": 120},
			{"label": m3, "fieldname": "m3", "fieldtype": "Float", "precision":2, "width": 120},
			{"label": "Total Offtake", "fieldname": "total_offtake", "fieldtype": "Float", "precision":2, "width": 120},
			{"label": "Ave. Daily Offtake", "fieldname": "ave_daily_offtake", "fieldtype": "Float", "precision":2, "width": 120},
			{"label": "Total Offtake (Case)", "fieldname": "total_offtake_case", "fieldtype": "Float", "precision":2, "width": 120},
			{"label": "Ave. Daily Offtake (Case)", "fieldname": "ave_daily_offtake_case", "fieldtype": "Float", "precision":2, "width": 120}
		]
	else: # Monthly Offtake
		columns = [
			{"label": "Division", "fieldname": "division", "fieldtype": "Data", "options": "Item Division", "width": 150},
			{"label": "Department", "fieldname": "department", "fieldtype": "Data", "options": "Item Department", "width": 150},
			{"label": "Section", "fieldname": "section", "fieldtype": "Data", "options": "Item Section", "width": 150},
			{"label": "Category", "fieldname": "category", "fieldtype": "Data", "options": "Item Category", "width": 150},
			{"label": "Item Name", "fieldname": "item_name", "fieldtype": "Data", "width": 250},
			{"label": "Barcode", "fieldname": "barcode", "fieldtype": "Data", "width": 200},
			{"label": "UOM", "fieldname": "uom", "fieldtype": "Data", "width": 60},
			{"label": "Case Pack", "fieldname": "content_qty", "fieldtype": "Data", "width": 80},
			{"label": "Total Offtake", "fieldname": "total_offtake", "fieldtype": "Float", "precision":2, "width": 120},
			{"label": "Ave. Daily Offtake", "fieldname": "ave_daily_offtake", "fieldtype": "Float", "precision":2, "width": 120},
			{"label": "Ave. Monthly Offtake", "fieldname": "ave_monthly_offtake", "fieldtype": "Float", "precision":2, "width": 120},
			{"label": "Total Offtake (Case)", "fieldname": "total_offtake_case", "fieldtype": "Float", "precision":2, "width": 120},
			{"label": "Ave. Daily Offtake (Case)", "fieldname": "ave_daily_offtake_case", "fieldtype": "Float", "precision":2, "width": 120},
			{"label": "Ave. Monthly Offtake (Case)", "fieldname": "ave_monthly_offtake_case", "fieldtype": "Float", "precision":2, "width": 120}
		]
	return columns

def get_data_total(from_date, to_date, branch, business_unit, supplier, division,  department, section, category):
	data = []
	where_clause = ""
	conditions = []

	to_date += datetime.timedelta(days=1) 

	if division != "":
		conditions.append("p.division_id = %s"%division)

	if department != "":
		conditions.append("p.department_id = %s"%department)

	if section != "":
		conditions.append("p.section_id = %s"%section)

	if category != "":
		conditions.append("p.category_id = %s"%category)

	conditions.append("p.supplier_id = %s"%supplier)
	conditions.append("p.product_type !='P' and p.product_type !='A'")

	where_clause = " AND ".join(conditions)
	if where_clause != "":
		where_clause = "WHERE " + where_clause

	branch_code = get_branch(branch, business_unit)


	client = get_clickhouse_client()

	branch_code = get_branch(branch, business_unit)

	# REGULAR SALES QUERY
	pos_query = """LEFT OUTER JOIN (select P1.product_code as product_code, sum(pos.amount) as total_amount, sum(pos.qty) as total_qty from greports.pos_data pos join 
				greports.product prod on pos.barcode = prod.barcode 
				join (select product_code, mfg_code from greports.product where product_type = '') P1 on P1.mfg_code = prod.mfg_code where branch = '%s' 
				and trans_date >= makeDate(%d,%d,%d) and trans_date < makeDate(%d,%d,%d)
				group by P1.product_code) pos on p.product_code = pos.product_code"""%(branch_code, from_date.year, from_date.month, from_date.day, to_date.year, to_date.month, to_date.day)
	
	# WHOLESALE SALES QUERY
	ws_query = """LEFT OUTER JOIN (select P1.product_code, sum(pos.amount) as total_amount, sum(pos.qty*prod.content_qty) as total_qty 
				from greports.pos_data pos join (select mfg_code, barcode, content_qty from greports.product where content_qty > 1 and product_type = 'P') 
				prod on pos.barcode = prod.barcode join (select product_code, mfg_code from greports.product where product_type = '') P1 on 
				P1.mfg_code = prod.mfg_code where branch = '%s' and trans_date >= makeDate(%d,%d,%d) and trans_date < makeDate(%d,%d,%d)
				group by P1.product_code) ws on p.product_code = ws.product_code"""%(branch_code, from_date.year, from_date.month, from_date.day, to_date.year, to_date.month, to_date.day)

	# PACKING QUERY
	pck_query = """LEFT OUTER JOIN (select mfg_code, max(content_qty) as content_qty from greports.product where status not in ('D','I') group by mfg_code) as pck on p.mfg_code = pck.mfg_code"""

	query = """SELECT p.item_name, p.barcode, p.base_unit, pos.total_qty, ws.total_qty, pck.content_qty, p.division_id, p.department_id, p.section_id, p.category_id from greports.product p %s %s %s %s"""%(pos_query, ws_query, pck_query,where_clause)

	rows = client.query(query).result_rows

	names = get_hierarchy_names(rows)

	for row in rows:
		pos = row[3] if row[3] is not None else 0
		ws = row[4] if row[4] is not None else 0
		total_offtake = pos + ws
		packing = float(row[5] if row[5] is not None else 1)
		data.append({
			"division": names["Item Division"].get(str(row[6]), row[6]),
			"department": names["Item Department"].get(str(row[7]), row[7]),
			"section": names["Item Section"].get(str(row[8]), row[8]),
			"category": names["Item Category"].get(str(row[9]), row[9]),
			"item_name": row[0],
			"barcode": row[1],
			"uom": row[2],
			"content_qty": row[5] if row[5] is not None else 1,
			"total_offtake": total_offtake,
			"total_offtake_case": float(total_offtake)/packing,
			"ave_daily_offtake": float(total_offtake) / float((to_date - from_date).days),
			"ave_daily_offtake_case": float(total_offtake)/packing / float((to_date - from_date).days),
			"ave_monthly_offtake": float(total_offtake) / float((to_date - from_date).days) * 30,
			"ave_monthly_offtake_case": 30 * float(total_offtake)/packing / float((to_date - from_date).days)
		})

	return data

def get_data_3months(from_date, to_date, branch, business_unit, supplier, division, department, section, category):
	data, m1_data, m2_data, m3_data = [], [], [], []
	raw_data = []
	where_clause = ""
	conditions = []
	m1, m2, m3 = 0,0,0
	
	m1_from= from_date
	m1_to = from_date + datetime.timedelta(days=29)
	m2_from = m1_to + datetime.timedelta(days=1)
	m2_to = m1_to + datetime.timedelta(days=29)
	m3_from = m2_to + datetime.timedelta(days=1)
	m3_to = to_date

	# print(m1_from, m1_to)
	# print(m2_from, m2_to)
	# print(m3_from, m3_to)

	total_data = get_data_total(from_date, to_date, branch, business_unit, supplier, division,  department, section, category)
	m1_data = get_data_total(m1_from, m1_to, branch, business_unit, supplier, division, department, section, category)
	m2_data = get_data_total(m2_from, m2_to, branch, business_unit, supplier, division, department, section, category)
	m3_data = get_data_total(m3_from, m3_to, branch, business_unit, supplier, division, department, section, category)

	for row in total_data:
		data.append({
			"division": row["division"],
			"department": row["department"],
			"section": row["section"],
			"category": row["category"],
			"item_name": row["item_name"],
			"barcode": row["barcode"],
			"uom": row["uom"],
			"content_qty": row["content_qty"],
			"total_offtake": row["total_offtake"],
			"total_offtake_case": row["total_offtake_case"],
			"ave_daily_offtake": row["total_offtake"]/90,
			"ave_daily_offtake_case": row["total_offtake_case"]/90,
			"m1": get_month_sales(m1_data, row["barcode"]),
			"m2": get_month_sales(m2_data, row["barcode"]),
			"m3": get_month_sales(m3_data, row["barcode"])
			})
			
	return data

def get_branch(branch, business_unit):
	if business_unit == "GROCERY":
		return branch
	else:
		return frappe.db.get_value("Site",{"branch_mapping":branch,"site_type_code":"SEA","business_unit":"DEPTSTORE"},"ref_code")
	
def get_hierarchy_names(rows):
	sources = {
		"Item Division": 6,
		"Item Department": 7,
		"Item Section": 8,
		"Item Category": 9
	}
	names = {}
	for doctype, idx in sources.items():
		ids = list({str(r[idx]) for r in rows if r[idx] is not None and r[idx] != ""})
		names[doctype] = {}
		if not ids:
			continue
		title_field = frappe.get_meta(doctype).title_field
		fields = ["name", title_field] if title_field else ["name"]
		for d in frappe.get_all(doctype, filters={"name": ["in", ids]}, fields=fields, limit_page_length=0):
			names[doctype][d["name"]] = d.get(title_field) or d["name"] if title_field else d["name"]
	return names

def get_month_sales(mlist, barcode):
	for m in mlist:
		if m['barcode'] == barcode:
			return m['total_offtake']
	return 0
