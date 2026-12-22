# Copyright (c) 2026, Gaisano IT and contributors
# For license information, please see license.txt

import frappe
from gaisano_reports.dbutils import get_clickhouse_client
from datetime import datetime

def execute(filters=None):
	columns, data = [], []

	report_type = filters.get("report_type")
	# supplier_id = None if filters.get("supplier") in ("", None) else filters.get("supplier")
	from_date = datetime.strptime(filters.get("from_date"),"%Y-%m-%d")
	to_date = datetime.strptime(filters.get("to_date"),"%Y-%m-%d")
	branches = filters.get("branch")
	days = (to_date - from_date).days + 1

	branch_list = get_branch_list(branches)

	columns = get_columns(report_type)
	data = get_data(report_type, branch_list, from_date, to_date, days)
	return columns, data

def get_data(report_type, branch_list, from_date, to_date, days, supplier_id = None):
	division, department, section, category, supplier, item = None, None, None, None, None, None
	data = []

	print(report_type)
	if report_type == "Score by Division":
		division = True
	elif report_type == "Score by Department":
		division = True
		department = True
	elif report_type == "Score by Section":
		division = True
		department = True
		section = True
	elif report_type == "Score by Category":
		division = True
		department = True
		section = True
		category = True
	elif report_type == "Score by Supplier":
		supplier = True
	elif report_type == "Score by Supplier & Category":
		division = True
		department = True
		section = True
		category = True
		supplier = True
	else:
		division = True
		department = True
		section = True
		category = True
		supplier = True
		item = True

	query = get_query(branch_list, from_date,to_date, days, division, department, section, category, supplier, item)
	print(query)
	client = get_clickhouse_client()
	rows = client.query(query).named_results()

	for row in rows:
		# print(row)
		data.append(row)
	return data

def get_query(branch_list, from_date, to_date, days, division=None, department=None, section=None, category=None, supplier=None, item=None):

	# SELECT R.*,  I.*, P.* from selfcheck.SkuAvailabilityRecords R join selfcheck.SkuAvailabilityItems I on I.parentId = R.serverRecordId join selfcheck.Products P on I.skuCode = P.skuCode;

	conditions = []
	category_levels = []
	category_join = []
	group_by = ""
	select_fields = ""
	key_str = ""
	category_select = ""
	category_join_str = ""
	query = """, count(DISTINCT R.scanningDate, I.skuCode) as scannedCount FROM selfcheck.SkuAvailabilityRecords R join selfcheck.SkuAvailabilityItems I on I.parentId = R.serverRecordId join selfcheck.Products P on I.skuCode = P.skuCode"""

	where_clause = " WHERE I.isScanned = True and R.branchId in {} and R.scanningDate BETWEEN makedate({},{},{}) and makeDate({},{},{})".format(branch_list, from_date.year, from_date.month, from_date.day, to_date.year, to_date.month, to_date.day)

	if division is not None:
		conditions.append("P.divisionId")
		category_levels.append('div.category_name as division')
		category_join.append("greports.category div on div.category_id = A.divisionId")
	if department is not None:
		conditions.append("P.departmentId")
		category_levels.append('dept.category_name as department')
		category_join.append("greports.category dept on dept.category_id = A.departmentId")
	if section is not None:
		conditions.append("P.sectionId")
		category_levels.append('sec.category_name as section')
		category_join.append("greports.category sec on sec.category_id = A.sectionId")
	if category is not None:
		conditions.append("P.categoryId")
		category_levels.append('cat.category_name as category')
		category_join.append("greports.category cat on cat.category_id = A.categoryId")
	if supplier is not None:
		conditions.append("P.supplier")
	if item is not None:
		conditions.append("P.skuCode")
		category_levels.append("concat(itm.name, '(',itm.primaryBarcode,')') as itemDetails")
		category_join.append("selfcheck.Products itm on itm.skuCode = A.skuCode")

	group_by = " , ".join(conditions)
	key_str = "concatWithSeparator('-',"+(",".join(conditions))+") as key_string, "
	select_fields = group_by
	all_items_fields = select_fields.replace("P.","A.")
	all_items_fields = all_items_fields.replace("A.supplier","A.supplier as supplier")
	category_select = ", ".join(category_levels)
	category_join_str = " JOIN ".join(category_join)

	if group_by != "":
		group_by = " GROUP BY " + group_by

	select_fields = "SELECT "+key_str+select_fields

	all_items_query = "("+select_fields + ", count(skuCode) as total_items from selfcheck.Products P "+group_by+") as A"

	scanned_query = "("+select_fields + query + where_clause + group_by+") as S"

	days_str = " {} as total_days".format(days)

	score_str = ", ((S.scannedCount/total_days)/A.total_items)*100 as score_percent "

	merged_query = "SELECT A.key_string, "+all_items_fields+","+category_select+", A.total_items, " + days_str + score_str+ ", S.scannedCount, S.scannedCount/total_days as avgScanned FROM "+all_items_query+" LEFT OUTER JOIN "+scanned_query+" on A.key_string = S.key_string JOIN "+category_join_str

	return merged_query

def get_columns(report_type):
	columns = []

	if report_type == "Score by Division":
		columns = [
			{"label": "Division", "fieldname": "division", "fieldtype": "Data", "width": 180},
			{"label": "Total Items", "fieldname": "total_items", "fieldtype": "Float", "Precision":2, "width": 100},
			{"label": "Ave. Items Scanned per Day", "fieldname": "avgScanned", "fieldtype": "Float", "Precision":2, "width": 150},
			{"label": "Score %", "fieldname": "score_percent", "fieldtype": "Percent", "Precision":2, "width": 180}
		]

	elif report_type == "Score by Department":
		columns = [
			{"label": "Division", "fieldname": "division", "fieldtype": "Data", "width": 180},
			{"label": "Department", "fieldname": "department", "fieldtype": "Data", "width": 180},
			{"label": "Total Items", "fieldname": "total_items", "fieldtype": "Float", "Precision":2, "width": 100},
			{"label": "Ave. Items Scanned per Day", "fieldname": "avgScanned", "fieldtype": "Float", "Precision":2, "width": 150},
			{"label": "Score %", "fieldname": "score_percent", "fieldtype": "Percent", "Precision":2, "width": 180}
		]

	elif report_type == "Score by Section":
		columns = [
			{"label": "Division", "fieldname": "division", "fieldtype": "Data", "width": 180},
			{"label": "Department", "fieldname": "department", "fieldtype": "Data", "width": 180},
			{"label": "Section", "fieldname": "section", "fieldtype": "Data", "width": 180},
			{"label": "Total Items", "fieldname": "total_items", "fieldtype": "Float", "Precision":2, "width": 100},
			{"label": "Ave. Items Scanned per Day", "fieldname": "avgScanned", "fieldtype": "Float", "Precision":2, "width": 150},
			{"label": "Score %", "fieldname": "score_percent", "fieldtype": "Percent", "Precision":2, "width": 180}
		]

	elif report_type == "Score by Category":
		columns = [
			{"label": "Division", "fieldname": "division", "fieldtype": "Data", "width": 180},
			{"label": "Department", "fieldname": "department", "fieldtype": "Data", "width": 180},
			{"label": "Section", "fieldname": "section", "fieldtype": "Data", "width": 180},
			{"label": "Category", "fieldname": "category", "fieldtype": "Data", "width": 180},
			{"label": "Total Items", "fieldname": "total_items", "fieldtype": "Float", "Precision":2, "width": 100},
			{"label": "Ave. Items Scanned per Day", "fieldname": "avgScanned", "fieldtype": "Float", "Precision":2, "width": 150},
			{"label": "Score %", "fieldname": "score_percent", "fieldtype": "Percent", "Precision":2, "width": 180}
		]

	elif report_type == "Score by Supplier":
		columns = [
			{"label": "Supplier", "fieldname": "supplier", "fieldtype": "Data", "width": 180},
			{"label": "Total Items", "fieldname": "total_items", "fieldtype": "Float", "Precision":2, "width": 100},
			{"label": "Ave. Items Scanned per Day", "fieldname": "avgScanned", "fieldtype": "Float", "Precision":2, "width": 150},
			{"label": "Score %", "fieldname": "score_percent", "fieldtype": "Percent", "Precision":2, "width": 180}
		]

	elif report_type == "Score by Supplier & Category":
		columns = [
			{"label": "Supplier", "fieldname": "supplier", "fieldtype": "Data", "width": 180},
			{"label": "Division", "fieldname": "division", "fieldtype": "Data", "width": 180},
			{"label": "Department", "fieldname": "department", "fieldtype": "Data", "width": 180},
			{"label": "Section", "fieldname": "section", "fieldtype": "Data", "width": 180},
			{"label": "Category", "fieldname": "category", "fieldtype": "Data", "width": 180},
			{"label": "Total Items", "fieldname": "total_items", "fieldtype": "Float", "Precision":2, "width": 100},
			{"label": "Ave. Items Scanned per Day", "fieldname": "avgScanned", "fieldtype": "Float", "Precision":2, "width": 150},
			{"label": "Score %", "fieldname": "score_percent", "fieldtype": "Percent", "Precision":2, "width": 180}
		]

	else:
		columns = [
			{"label": "Division", "fieldname": "division", "fieldtype": "Data",  "width": 180},
			{"label": "Department", "fieldname": "department", "fieldtype": "Data", "width": 180},
			{"label": "Section", "fieldname": "section", "fieldtype": "Data", "width": 180},
			{"label": "Category", "fieldname": "category", "fieldtype": "Data", "width": 180},
			{"label": "Supplier", "fieldname": "supplier", "fieldtype": "Data", "width": 180},
			{"label": "SKU", "fieldname": "itemDetails", "fieldtype": "Data", "width": 250},
			{"label": "Total Days", "fieldname": "total_days", "fieldtype": "Float", "Precision":2, "width": 100},
			{"label": "Days Found", "fieldname": "scannedCount", "fieldtype": "Float", "Precision":2,"width": 150},
			{"label": "Score %", "fieldname": "score_percent", "fieldtype": "Percent", "Precision":2, "width": 180}
		]
	
	return columns

def get_branch_list(branches):
	branch_str = "("
	cur_branch = ""
	for i, branch in enumerate(branches):
		if i == 0:
			cur_branch = branch
			branch_str += "%s"%(str(get_site_code(cur_branch)))
		else:
			cur_branch = branch
			branch_str += ",%s"%(str(get_site_code(cur_branch)))
	branch_str += ")"
	return branch_str

def get_category_name(cat_type, id):
	if cat_type == "division":
		return frappe.db.get_value("Item Division", id, "category_name")
	elif cat_type == "department":
		return frappe.db.get_value("Item Department", id, "category_name")
	elif cat_type == "section":
		return frappe.db.get_value("Item Section", id, "category_name")
	elif cat_type == "category":
		return frappe.db.get_value("Item Category", id, "category_name")

def get_supplier_name(supplier_id):
	return frappe.db.get_value("Supplier", supplier_id, "supplier_name")

def get_site_code(branch):
	branchId = frappe.db.get_value("Site",{"branch_mapping":branch, "site_type_code":"SEA", "business_unit":"GROCERY"},"site_code")
	return int(branchId) if branchId is not None else 99999

def get_sku_details(skuCode):
	query = """SELECT concat(name, '(',primaryBarcode,')') from selfcheck.Products"""
	client = get_clickhouse_client()
	results = client.query(query).result_rows
	if len(results)>0:
		return results[0][0]
	else:
		return "SKU Code ({}) Not Found".format(skuCode)