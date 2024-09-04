from __future__ import unicode_literals
import frappe
from frappe import _
from frappe.utils import flt, cint
import json
import requests
import unidecode

@frappe.whitelist()
def vietqr_generate(doctype, docname):
	result = {
		'result' : "Error",
		'message' : "",
	}

	data, message = get_data(doctype, docname)
	
	if message!="":
		result["message"] = message
		return result

	if not data:
		result["message"] = _("Can not get info payment")
		return result
	
	client_id = frappe.db.get_single_value("VietQR Settings", "client_id")
	api_key = frappe.db.get_single_value("VietQR Settings", "api_key")

	try:
		headers = {
			'Content-Type': 'application/json',
			'x-client-id' : client_id,
			'x-api-key' : api_key,
		}
		
		url = 'https://api.vietqr.io/v2/generate'
		r = requests.post(url, data=json.dumps(data), headers=headers)

		if r.status_code not in [201,200]:
			raise

		r = r.json()

		if r.get("code")=="00":
			result['result'] = "OK"
			result['message'] = r.get("data").get("qrDataURL")
		else:
			result['message'] = r.get("desc")

	except Exception as e:
		result['message'] = r.get("desc")
	
	return result

def get_data(doctype, docname):
	message = ""
	bank_account = None
	bank_bin = None
	data = {}

	doc = frappe.get_doc(doctype, docname)

	if not doc.custom_bank_account:
		message = _("Please input bank account")
		return data, message
	
	bank_account = frappe.get_doc("Bank Account", doc.custom_bank_account)
	
	bank_bin = frappe.db.get_value("Bank", bank_account.bank, "custom_bin") or None

	if not bank_bin:
		message = _("Please fill BIN for {0}").format(bank_account.bank)
		return data, message
	
	add_info =  "ERP {0}".format(unidecode.unidecode(doc.name)[:21])

	data = {
		"accountNo": bank_account.bank_account_no,
		"accountName": bank_account.account_name,
		"acqId": bank_bin, # BIN of bank: https://api.vietqr.io/v1/banks
		"addInfo": add_info,
		"amount": doc.grand_total,
		"format": "vietqr_net"
	}
	return data, message
