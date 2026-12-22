import frappe
from datetime import datetime
from gaisano_reports.dbutils import get_clickhouse_client

@frappe.whitelist()
def get_branches():
    branch_list = []
    client = get_clickhouse_client()
    query = """SELECT * from selfcheck.Branches"""
    rows = client.query(query).result_rows

    for row in rows:
        branch_list.append({
            "id": row[0],
            "code": row[1],
            "name": row[2]
        })
    return branch_list

@frappe.whitelist()
def get_categorizations():
    categorization_list = []

    divisions = get_gr_categories('DIVISION', None)

    print(divisions)
    departments = get_gr_categories('DEPARTMENT', divisions)
    sections = get_gr_categories('SECTION', departments)
    categories = get_gr_categories('CATEGORY', sections)

    categorization_list.extend(divisions)
    categorization_list.extend(departments)
    categorization_list.extend(sections)
    categorization_list.extend(categories)
    
    return categorization_list

@frappe.whitelist()
def get_alternate_barcodes():
    barcode_list = []
    client = get_clickhouse_client()
    query = """SELECT id, barcode, productId from selfcheck.AlternateBarcodes"""
    rows = client.query(query).result_rows

    for row in rows:
        barcode_list.append({
            "id": int(row[0]),
            "barcode": row[1],
            "productId": int(row[2])
        })
    return barcode_list

@frappe.whitelist()
def get_products():
    product_list = []
    client = get_clickhouse_client()
    query = """SELECT id, skuCode, name, primaryBarcode, supplier, divisionId, departmentId, sectionId, categoryId FROM selfcheck.Products"""
    rows = client.query(query).result_rows

    for row in rows:
        product_list.append({
            "id": int(row[0]),
            "skuCode": row[1],
            "name": row[2],
            "primaryBarcode": row[3],
            "supplier": row[4],
            "divisionId": int(row[5]),
            "departmentId": int(row[6]),
            "sectionId": int(row[7]),
            "categoryId": int(row[8])
        })
    return product_list

@frappe.whitelist()
def check_sku_availability_exists(deviceId, localRecordId):
    client = get_clickhouse_client()
    query = """SELECT serverRecordId from selfcheck.SkuAvailabilityRecords where deviceId = '{}' and localRecordId = '{}'""".format(deviceId, localRecordId)
    rows = client.query(query).result_rows

    if len(rows) > 0:
        return {"exists":True, "serverRecordId": rows[0][0]}
    else:
        return {"exists":False}


#### POST METHODS ####
@frappe.whitelist()
def submit_sku_availability(args=None):
    import json
    if frappe.request.data:
        payload = json.loads(frappe.request.data)
        insert_into_sku_availability_records(payload)
    else:
        frappe.throw("No data received")


##### NON-WHITELISTED FUNCTIONS #####

def get_gr_categories(level, cat_ids=None):
    category_list = []
    
    cat_ids = "(1, 2, 3, 4, 28219, 53873)" if level == 'DIVISION' else get_parent_string(cat_ids)

    client = get_clickhouse_client()
    if level == 'DIVISION':
        query = """SELECT id, name, level, parentID from selfcheck.Categorizations where level = '{}' and id in """.format(level) + cat_ids
    else:
        query = """SELECT id, name, level, parentID from selfcheck.Categorizations where level = '{}' and parentID in """.format(level) + cat_ids

    print("Query: ", query)
    rows = client.query(query).result_rows

    for row in rows:
        category_list.append({
            "id": row[0],
            "name": row[1],
            "level": row[2],
            "parentId": int(row[3])
        })
    return category_list

def get_parent_string(parentids):
    id_string = "("
    for i,row in enumerate(parentids):
        id_string += str(row['id']) + "," if i < len(parentids) - 1 else str(row['id'])
    id_string += ")"

    return id_string

def insert_into_sku_availability_records(skucheckrecord):
    
    client = get_clickhouse_client()

    deviceId = skucheckrecord['deviceId'] #insert 2nd
    localRecordId = skucheckrecord['localRecordId'] # insert 3rd
    scanningDate = skucheckrecord['scanningDate']
    datetime_obj = datetime.strptime(scanningDate,"%Y-%m-%d") #insert 4ths
    date_str = "makeDate({},{},{})".format(datetime_obj.year, datetime_obj.month, datetime_obj.day)
    branchId = skucheckrecord['branchId'] #insert 5th

    serverRecordId = deviceId + "-" + scanningDate + "#"+ str(branchId)+"-"+str(localRecordId) #insert FIRST as the PK
    print("SERVER_RECORD ID:",serverRecordId)
    skucheckrecord['serverRecordId'] = serverRecordId

    branchName = skucheckrecord['branchName'] #insert 6th
    divisionId = skucheckrecord['divisionId'] #insert 7th
    departmentId = skucheckrecord['departmentId'] #insert 8th
    sectionId = skucheckrecord['sectionId'] #insert 9th
    categoryId = skucheckrecord['categoryId'] #insert 10th

    items = skucheckrecord['items'] #insert last
    
    try:
        for i, item in enumerate(items):
            item['parentId'] = serverRecordId
            item['itemId'] = serverRecordId+"-"+item['skuCode']
            temp_desc = item['productName'].replace("'", "\\'")
            item['productName'] = temp_desc

            if item['isScanned'] == True:
                child_query = """INSERT INTO selfcheck.SkuAvailabilityItems (parentId, itemId, productId, skuCode, productName, primaryBarcode, isScanned, matchedBarcode, scannedAtMillis)"""
                child_query += """ VALUES ('{}','{}',{},'{}','{}','{}',{},'{}',{})""".format(serverRecordId, serverRecordId+"-"+item['skuCode'], int(item['productId']), item['skuCode'], item['productName'], item['primaryBarcode'], item['isScanned'], item['matchedBarcode'], item['scannedAtMillis'])
            else:
                child_query = """INSERT INTO selfcheck.SkuAvailabilityItems (parentId, itemId, productId, skuCode, productName, primaryBarcode, isScanned)"""
                child_query += """ VALUES ('{}','{}',{},'{}','{}','{}',{})""".format(serverRecordId, serverRecordId+"-"+item['skuCode'], int(item['productId']), item['skuCode'], item['productName'], item['primaryBarcode'], item['isScanned'])
            cres = client.query(child_query)

    except Exception as e:
        delete_query = """delete from selfcheck.SkuAvailabilityItems where parentId = '{}'""".format(serverRecordId)
        res = client.query(delete_query)
        frappe.throw("Error inserting child records: {}".format(str(e)))

    else:
        try:
            parent_query = """INSERT INTO selfcheck.SkuAvailabilityRecords (serverRecordId, deviceId, localRecordId, scanningDate, branchId, branchName, divisionId, departmentId, sectionId, categoryId)
                    VALUES ('{}','{}',{},{},{},'{}',{},{},{},{})""".format(serverRecordId, deviceId, localRecordId, date_str, branchId, branchName, divisionId, departmentId, sectionId, categoryId)
            res = client.query(parent_query)
            
        except Exception as e:
            delete_children = """delete from selfcheck.SkuAvailabilityItems where parentId = '{}'""".format(serverRecordId)
            res = client.query(delete_children)
            delete_parent = """delete from selfcheck.SkuAvailabilityRecords where serverRecordId = '{}'""".format(serverRecordId)
            res = client.query(delete_parent)
            frappe.throw("Error inserting parent record: {}".format(str(e)))