from __future__ import unicode_literals
import frappe
from frappe import _
from frappe.utils import flt, cint
import json
import requests
import re
import unidecode
from qr_pay import QRPay
from pyqrcode import create as qrcreate
import io
from base64 import b64encode, b32encode

def remove_accent(text):
    return unidecode.unidecode(text)

def clean_text(text):
    text = remove_accent(text)
    text = re.sub(r"[^a-zA-Z0-9\s\/\.,]", "", text)  
    text = re.sub(r"\s+", " ", text).strip()
    return text

@frappe.whitelist()
def qrcode_generate(qrcode_data):
	c = qrcreate(qrcode_data)
	s = io.BytesIO()
	c.png(s, scale=3)
	encoded = "data:image/png;base64," + b64encode(s.getvalue()).decode("ASCII")
	return encoded

@frappe.whitelist()
def vietqr_generate(bank_account, amount, add_info, template="qr_only"):
	result = {
		'result' : "Error",
		'message' : "",
	}

	data, message = get_data(bank_account, amount, add_info, template)

	if message!="":
		result["message"] = message
		return result

	if not data:
		result["message"] = _("Can not get info payment")
		return result
	

	vietqr_enable = frappe.db.get_single_value("VietQR Settings", "enable")

	# Run VietQR
	if vietqr_enable:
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
				print(result['message'])
			else:
				result['message'] = r.get("desc")

		except Exception as e:
			result['message'] = r.get("desc")
	# Run QRPay
	else:
		data_qrpay = {
			"bin_id": data["acqId"],
			"consumer_id": data["accountNo"],
			"transaction_amount": cint(data["amount"]),
			"purpose_of_transaction": data["addInfo"]
		}

		qr_pay = QRPay(**data_qrpay)
		code = qr_pay.code
		result['result'] = "OK"
		result['message'] = qrcode_generate(code)
	
	return result

def get_data(bank_account, amount, add_info, template):
	message = ""
	bank_bin = None
	data = {}

	if not bank_account:
		message = _("Please input bank account")
		return data, message
	
	doc_bank_account = frappe.get_doc("Bank Account", bank_account)
	
	bank_bin = frappe.db.get_value("Bank", doc_bank_account.bank, "custom_bin") or None

	if not bank_bin:
		message = _("Please fill BIN for {0}").format(doc_bank_account.bank)
		return data, message
	
	add_info = clean_text(add_info)
	max_length = cint(frappe.db.get_single_value("VietQR Settings", "max_length"))
	if  max_length > 0 and len(add_info) > max_length:
		add_info = add_info[:max_length]

	data = {
		"accountNo": doc_bank_account.bank_account_no,
		"accountName": doc_bank_account.account_name,
		"acqId": bank_bin, # BIN of bank: https://api.vietqr.io/v1/banks
		"addInfo": add_info,
		"amount": amount,
		"template": template
	}

	return data, message
