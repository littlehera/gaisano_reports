// Copyright (c) 2026, Gaisano IT and contributors
// For license information, please see license.txt

frappe.query_reports["Top SKU Selling Area Availability"] = {
	"filters": [
		{
		"fieldname": "report_type",
		"fieldtype": "Select",
		"label": "Report Type",
		"options": ["Score by Division", "Score by Department", "Score by Section", "Score by Category", "Score by Supplier", "Score by Supplier & Category","Score by SKU"],
		"reqd": 1
		},
		{
		"fieldname": "from_date",
		"fieldtype": "Date",
		"label": "From Date",
		"reqd": 1
		},
		{
		"fieldname": "to_date",
		"fieldtype": "Date",
		"label": "To Date",
		"reqd": 1
		},
		{
		"fieldname": "branch",
		"fieldtype": "MultiSelectList",
		"label": "Branch",
		"options": "Branch",
		"get_data": function (txt) {
				return frappe.db.get_link_options("Branch", txt);
			},
			get_query: () => {
				return {
					filters: {}
				};
			},
		"reqd": 1
		},
		{
		"fieldname": "supplier",
		"fieldtype": "Link",
		"label": "Supplier",
		"options": "Supplier",
		"reqd": 0
		}
	]
};
