# Copyright (c) 2025, Gaisano IT and contributors
# For license information, please see license.txt

import frappe, datetime, json
from gaisano_reports.dbutils import get_clickhouse_client
import pandas as pd


def execute(filters=None):
	columns, data = [], []

	bu = filters.get('business_unit')
	from_date = datetime.datetime.strptime(filters.get('from_date'),"%Y-%m-%d")
	to_date = datetime.datetime.strptime(filters.get('to_date'),"%Y-%m-%d")+datetime.timedelta(days=1)

	ly_from_date = datetime.datetime(from_date.year -1, from_date.month, from_date.day)
	ly_to_date = datetime.datetime(to_date.year -1, to_date.month, to_date.day)

	report_type = filters.get('report_type')
	branch = filters.get("branch")
	division = filters.get("division")
	department = filters.get("department")
	section = filters.get("section")
	category = filters.get("category")
	supplier = filters.get("supplier")

	if branch is None or branch == []:
		frappe.throw("Please select Branch/es!")

	branch_map = get_branch_map(bu, branch)
	division_list = get_division_list(bu, division)
	supplier_list = get_supplier_list(supplier)

	data = get_query_data(ly_from_date, ly_to_date, from_date, to_date, branch_map, division_list, division, department, section, category, supplier_list, report_type)

	# df = pd.DataFrame(data)
	# data.extend(df.groupby(["division", "department", "section"])[["ly_amount_concession","ty_amount_concession", "ly_amount_outright", "ty_amount_outright", "ly_amount_total", "ty_amount_total"]].sum().reset_index().to_dict("records"))
	# data.extend(df.groupby(["division", "department"])[["ly_amount_concession","ty_amount_concession", "ly_amount_outright", "ty_amount_outright", "ly_amount_total", "ty_amount_total"]].sum().reset_index().to_dict("records"))
	# data.extend(df.groupby(["division"])[["ly_amount_concession","ty_amount_concession", "ly_amount_outright", "ty_amount_outright", "ly_amount_total", "ty_amount_total"]].sum().reset_index().to_dict("records"))

	# data = data_sort(data)

	columns = []

	columns.extend([
		{"fieldname": "division", "label": "Division", "fieldtype": "Link", "options": "Item Division", "width": 150},
		{"fieldname": "department", "label": "Department", "fieldtype": "Data", "options": "Item Department", "width": 150},
		{"fieldname": "section", "label": "Section", "fieldtype": "Data", "options": "Item Section", "width": 150},
		{"fieldname": "category", "label": "Category", "fieldtype": "Data", "options": "Item Category", "width": 150},
		{"fieldname": "supplier", "label": "Supplier", "fieldtype": "Data", "width": 180},
	])

	if len(branch_map) > 1:
		columns.append({"fieldname": "branch", "label": "Branch", "fieldtype": "Data", "width": 150})

	if report_type == "Item":
		columns.extend([
			{"fieldname": "barcode", "label": "Barcode", "fieldtype": "Data", "width": 140},
			{"fieldname": "item_description", "label": "Item Description", "fieldtype": "Data", "width": 250},
		])

	columns.extend([
		{"fieldname": "ly_amount_concession", "label": "LY Concession", "fieldtype": "Currency", "width": 120},
		{"fieldname": "ty_amount_concession", "label": "TY Concession", "fieldtype": "Currency", "width": 120},
		{"fieldname": "growth_concession", "label": "Growth Concession", "fieldtype": "Percent", "precision": 2, "width": 120},
		{"fieldname": "ly_amount_outright", "label": "LY Outright", "fieldtype": "Currency", "width": 120},
		{"fieldname": "ty_amount_outright", "label": "TY Outright", "fieldtype": "Currency", "width": 120},
		{"fieldname": "growth_outright", "label": "Growth Outright", "fieldtype": "Percent", "precision": 2, "width": 120},
		{"fieldname": "ly_amount_total", "label": "LY Total", "fieldtype": "Currency", "width": 120},
		{"fieldname": "ty_amount_total", "label": "TY Total", "fieldtype": "Currency", "width": 120},
		{"fieldname": "growth_total", "label": "Growth Total", "fieldtype": "Percent", "precision": 2, "width": 120},
		{"fieldname": "ly_sales_at_cost_concession", "label": "LY Concession Sales at Cost", "fieldtype": "Currency", "width": 120},
		{"fieldname": "ty_sales_at_cost_concession", "label": "TY Concession Sales at Cost", "fieldtype": "Currency", "width": 120},
		{"fieldname": "growth_sales_at_cost_concession", "label": "Growth Concession Sales at Cost", "fieldtype": "Percent", "precision": 2, "width": 120},
		{"fieldname": "ly_sales_at_cost_outright", "label": "LY Outright Sales at Cost", "fieldtype": "Currency", "width": 120},
		{"fieldname": "ty_sales_at_cost_outright", "label": "TY Outright Sales at Cost", "fieldtype": "Currency", "width": 120},
		{"fieldname": "growth_sales_at_cost_outright", "label": "Growth Outright Sales at Cost", "fieldtype": "Percent", "precision": 2, "width": 120},
		{"fieldname": "ly_sales_at_cost_total", "label": "LY Total Sales at Cost", "fieldtype": "Currency", "width": 120},
		{"fieldname": "ty_sales_at_cost_total", "label": "TY Total Sales at Cost", "fieldtype": "Currency", "width": 120},
		{"fieldname": "growth_sales_at_cost_total", "label": "Growth Total Sales at Cost", "fieldtype": "Percent", "precision": 2, "width": 120}
	])

	return columns, data


def get_query_data(ly_from_date, ly_to_date, from_date, to_date, branch_map, division_list=None, division=None, department=None, section=None, category=None, supplier_list=None, report_type="Category"):
	item_level = report_type == "Item"
	data = []
	conditions = []
	ly_conditions = []
	main_where_conditions = []
	where_clause = ""	
	ly_where_clause = ""
	main_where_clause = ""
	group_by_clause = ""
	group_by_list = []

	client = get_clickhouse_client()

	supplier_names = get_supplier_names()

	branch_codes = list(branch_map.keys())
	branches = to_sql_list(branch_codes, "(", ")")
	branch_array = to_sql_list(branch_codes, "[", "]")

	prod_id_expr = "concat(prod.division_id, '-', prod.department_id, '-', prod.section_id, '-', prod.category_id, '-', coalesce(toString(prod.%s), ''))"%("supplier_id")
	main_id_expr = "concat(division_id, '-', department_id, '-', section_id, '-', category_id, '-', coalesce(toString(%s), ''))"%("supplier_id")

	main_item_select = ""
	outer_item_select = ""
	if item_level:
		prod_id_expr = prod_id_expr[:-1] + ", '-', toString(prod.barcode))"
		main_id_expr = main_id_expr[:-1] + ", '-', toString(barcode))"
		main_item_select = ", barcode, %s as item_description"%("item_name")
		outer_item_select = ", E.barcode, E.item_description"

	prod_id_expr = prod_id_expr[:-1] + ", '-', toString(pos.branch))"
	main_id_expr = main_id_expr[:-1] + ", '-', toString(branch_code))"

	group_by_list.append("prod.division_id")
	group_by_list.append("prod.department_id")
	group_by_list.append("prod.section_id")
	group_by_list.append("prod.category_id")
	group_by_list.append("prod.%s"%("supplier_id"))
	if item_level:
		group_by_list.append("prod.barcode")
	group_by_list.append("id")

	conditions.append("pos.trans_date >= makeDate(%d, %d, %d) and trans_date < makeDate(%d, %d, %d)"%(from_date.year, from_date.month, from_date.day, to_date.year, to_date.month, to_date.day))
	ly_conditions.append("pos.trans_date >= makeDate(%d, %d, %d) and trans_date < makeDate(%d, %d, %d)"%(ly_from_date.year, ly_from_date.month, ly_from_date.day, ly_to_date.year, ly_to_date.month, ly_to_date.day))

	if branches != "" and branches is not None:
		conditions.append("pos.branch in %s"%(branches))
		ly_conditions.append("pos.branch in %s"%(branches))
	
	if division != "" and division is not None:
		conditions.append("prod.division_id = %s"%(division))
		ly_conditions.append("prod.division_id = %s"%(division))
		main_where_conditions.append("division_id = %s"%(division))

	if department != "" and department is not None:
		conditions.append("prod.department_id = %s"%(department))
		ly_conditions.append("prod.department_id = %s"%(department))
		main_where_conditions.append("department_id = %s"%(department))

	if section != "" and section is not None:
		conditions.append("prod.section_id = %s"%(section))
		ly_conditions.append("prod.section_id = %s"%(section))
		main_where_conditions.append("section_id = %s"%(section))

	if category != "" and category is not None:
		conditions.append("prod.category_id = %s"%(category))
		ly_conditions.append("prod.category_id = %s"%(category))
		main_where_conditions.append("category_id = %s"%(category))

	if division_list !="" and division_list is not None:
		conditions.append("prod.division_id in %s"%division_list)
		ly_conditions.append("prod.division_id in %s"%division_list)
		main_where_conditions.append("division_id in %s "%division_list)

	if supplier_list != "" and supplier_list is not None:
		conditions.append("prod.%s in %s"%("supplier_id", supplier_list))
		ly_conditions.append("prod.%s in %s"%("supplier_id", supplier_list))
		main_where_conditions.append("%s in %s"%("supplier_id", supplier_list))

	group_by_clause = ",".join(group_by_list)
	if group_by_clause != "":
		group_by_clause = " group by " + group_by_clause + " order by " + group_by_clause

	main_where_clause = " AND ".join(main_where_conditions)
	if main_where_clause != "":
		main_where_clause = "WHERE " + main_where_clause

	where_clause = " AND ".join(conditions)
	if where_clause != "":
		where_clause = "WHERE " + where_clause

	ly_where_clause = " AND ".join(ly_conditions)
	if ly_where_clause != "":
		ly_where_clause = "WHERE " + ly_where_clause
	
	
	ty_con_query = """LEFT OUTER JOIN (select prod.division_id, prod.department_id, prod.section_id, prod.category_id, prod.%s as supplier_id,
				%s as id, sum(pos.amount) as amount, sum(pos.qty * pos.cost) as cost from greports.product prod 
				join greports.pos_data pos on pos.barcode = prod.barcode %s and prod.is_concession = True %s) AS A on A.id = E.id"""%("supplier_id", prod_id_expr, where_clause, group_by_clause)
	
	ty_or_query = """LEFT OUTER JOIN (select prod.division_id, prod.department_id, prod.section_id, prod.category_id, prod.%s as supplier_id,
				%s as id, sum(pos.amount) as amount, sum(pos.qty * pos.cost) as cost from greports.product prod 
				join greports.pos_data pos on pos.barcode = prod.barcode %s and prod.is_concession = False %s) AS B on B.id = E.id"""%("supplier_id", prod_id_expr, where_clause, group_by_clause)

	ly_con_query = """LEFT OUTER JOIN (select prod.division_id, prod.department_id, prod.section_id, prod.category_id, prod.%s as supplier_id,
	 			%s as id, sum(pos.amount) as amount, sum(pos.qty * pos.cost) as cost from greports.product prod 
				join greports.pos_data pos on pos.barcode = prod.barcode %s and prod.is_concession = True %s) AS C on C.id = E.id"""%("supplier_id", prod_id_expr, ly_where_clause, group_by_clause)
	
	ly_or_query = """LEFT OUTER JOIN (select prod.division_id, prod.department_id, prod.section_id, prod.category_id, prod.%s as supplier_id,
	 			%s as id, sum(pos.amount) as amount, sum(pos.qty * pos.cost) as cost from greports.product prod 
				join greports.pos_data pos on pos.barcode = prod.barcode %s and prod.is_concession = False %s) AS D on D.id = E.id"""%("supplier_id", prod_id_expr, ly_where_clause, group_by_clause)

	main_query = """select E.division_id, E.department_id, E.section_id, E.category_id, E.supplier_id, E.id , A.amount as ty_con, B.amount as ty_or,
				C.amount as ly_con, D.amount as ly_or,
				A.cost as ty_con_cost, B.cost as ty_or_cost, C.cost as ly_con_cost, D.cost as ly_or_cost,
				E.branch_code %s from (select distinct division_id, department_id, section_id, category_id, %s as supplier_id,
				arrayJoin(%s) as branch_code, %s as id %s from greports.product %s) E %s %s %s %s"""%(outer_item_select, "supplier_id", branch_array, main_id_expr, main_item_select, main_where_clause, ty_con_query, ty_or_query, ly_con_query, ly_or_query)

	rows = client.query(main_query).result_rows

	name_cache = {}
	def cached_name(cat_type, id):
		key = (cat_type, id)
		if key not in name_cache:
			name_cache[key] = get_category_name(cat_type, id)
		return name_cache[key]

	for row in rows:
		supplier_id = row[4]
		ty_con = row[6] if row[6] is not None else 0
		ty_or = row[7] if row[7] is not None else 0
		ly_con = row[8] if row[8] is not None else 0
		ly_or = row[9] if row[9] is not None else 0
		ty_con_cost = row[10] if row[10] is not None else 0
		ty_or_cost = row[11] if row[11] is not None else 0
		ly_con_cost = row[12] if row[12] is not None else 0
		ly_or_cost = row[13] if row[13] is not None else 0
		branch_code = row[14]

		if supplier_id is None or str(supplier_id) == "":
			supplier_name = ""
		else:
			supplier_name = supplier_names.get(str(supplier_id), str(supplier_id))

		data.append({
			"id":row[5],
			"division": cached_name("division", row[0]),
			"department": cached_name("department", row[1]),
			"section": cached_name("section", row[2]),
			"category": cached_name("category", row[3]),
			"supplier": supplier_name,
			"branch": branch_map.get(str(branch_code), str(branch_code)),
			"barcode": row[15] if item_level else None,
			"item_description": row[16] if item_level else None,
			"division_no": row[0],
			"department_no": row[1],
			"section_no": row[2],
			"category_no": row[3],
			"supplier_no": supplier_id,
			"ty_amount_concession": ty_con,
			"ty_amount_outright": ty_or,
			"ly_amount_concession": ly_con,
			"ly_amount_outright": ly_or,
			"ty_amount_total": ty_con + ty_or,
			"ly_amount_total": ly_con + ly_or,
			"ty_sales_at_cost_concession": ty_con_cost,
			"ty_sales_at_cost_outright": ty_or_cost,
			"ly_sales_at_cost_concession": ly_con_cost,
			"ly_sales_at_cost_outright": ly_or_cost,
			"ty_sales_at_cost_total": ty_con_cost + ty_or_cost,
			"ly_sales_at_cost_total": ly_con_cost + ly_or_cost,
			"growth_concession": ((ty_con - ly_con)/ly_con*100) if ly_con != 0 else 0,
			"growth_outright": ((ty_or - ly_or)/ly_or*100) if ly_or != 0 else 0,
			"growth_total": ((ty_con + ty_or - ly_con - ly_or)/ (ly_con + ly_or)*100) if (ly_con + ly_or) != 0 else 0,
			"growth_sales_at_cost_concession": ((ty_con_cost - ly_con_cost)/ly_con_cost*100) if ly_con_cost != 0 else 0,
			"growth_sales_at_cost_outright": ((ty_or_cost - ly_or_cost)/ly_or_cost*100) if ly_or_cost != 0 else 0,
			"growth_sales_at_cost_total": ((ty_con_cost + ty_or_cost - ly_con_cost - ly_or_cost)/ (ly_con_cost + ly_or_cost)*100) if (ly_con_cost + ly_or_cost) != 0 else 0
		})
	
	data.sort(key=lambda x: (x["division"] or "", x["department"] or "", x["section"] or "", x["category"] or "", x["supplier"] or "", x["item_description"] or "", str(x["barcode"] or ""), x["branch"] or ""))

	return data


def to_sql_list(values, open_char="(", close_char=")"):
	escaped = []
	for v in values:
		v = str(v).replace("\\", "\\\\").replace("'", "\\'")
		escaped.append("'%s'"%(v))
	return open_char + ",".join(escaped) + close_char


def get_branch_map(bu, branches):
	branch_map = {}
	for branch in branches:
		if bu == "GROCERY":
			code = branch
		else:
			code = get_branch_refcode(branch)
		branch_map[str(code)] = branch
	return branch_map

def get_branch_refcode(branch_mapping):
	return frappe.db.get_value("Site", {"branch_mapping": branch_mapping, "site_type_code":"SEA", "business_unit": "DEPTSTORE"}, "ref_code")

def get_division_list(bu,division):
	division_list = "("
	if division != "" and division is not None:
		return "("+str(division)+")"
	else:
		divisions = frappe.db.get_list("Item Division",filters={"business_unit":bu},pluck="name")
		for i,division in enumerate(divisions):
			if i == 0:
				division_list += str(division)
			else:
				division_list += ","+(str(division))
		division_list += ")"
	return division_list

def get_supplier_list(suppliers):
	if suppliers is None or suppliers == "" or suppliers == []:
		return None

	if isinstance(suppliers, str):
		try:
			suppliers = json.loads(suppliers)
		except ValueError:
			suppliers = [suppliers]
	if not isinstance(suppliers, (list, tuple)):
		suppliers = [suppliers]

	escaped = []
	for s in suppliers:
		s = str(s).replace("\\", "\\\\").replace("'", "\\'")
		escaped.append("'%s'"%(s))

	if not escaped:
		return None
	return "(" + ",".join(escaped) + ")"

def get_supplier_names():
	suppliers = frappe.get_all("Supplier", fields=["name", "supplier_name"])
	return {str(s.name): (s.supplier_name or s.name) for s in suppliers}

def get_category_name(cat_type, id):
	if cat_type == "division":
		return frappe.db.get_value("Item Division", id, "category_name")
	elif cat_type == "department":
		return frappe.db.get_value("Item Department", id, "category_name")
	elif cat_type == "section":
		return frappe.db.get_value("Item Section", id, "category_name")
	elif cat_type == "category":
		return frappe.db.get_value("Item Category", id, "category_name")
