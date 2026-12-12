app_name = "arapl_customization"
app_title = "Arapl Customization"
app_publisher = "8848digital"
app_description = "Custom app for arapl"
app_email = "shubham8848@digital.com"
app_license = "mit"

# Apps
# ------------------

# required_apps = []

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "arapl_customization",
# 		"logo": "/assets/arapl_customization/logo.png",
# 		"title": "Arapl Customization",
# 		"route": "/arapl_customization",
# 		"has_permission": "arapl_customization.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/arapl_customization/css/arapl_customization.css"
app_include_js = [
	"/assets/arapl_customization/js/get_expense_account.js",
	"/assets/arapl_customization/js/arapl_mis_nav.js",
]

# Arapl: document status banner on every print format
pdf_body_html = "arapl_customization.print_status.pdf_body_html"

# include js, css files in header of web template
# web_include_css = "/assets/arapl_customization/css/arapl_customization.css"
# web_include_js = "/assets/arapl_customization/js/arapl_customization.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "arapl_customization/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
doctype_js = {
	"Material Request": "custom_stock/customization/material_request/material_request.js",
	"Purchase Order": "custom_buying/customization/purchase_order/purchase_order.js",
}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "arapl_customization/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "arapl_customization.utils.jinja_methods",
# 	"filters": "arapl_customization.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "arapl_customization.install.before_install"
# after_install = "arapl_customization.install.after_install"

# Budget Control: roles and the Budget Revision approval workflow (only created if missing)
after_install = "arapl_customization.budget_control.setup.after_migrate"
after_migrate = "arapl_customization.budget_control.setup.after_migrate"

# Uninstallation
# ------------

# before_uninstall = "arapl_customization.uninstall.before_uninstall"
# after_uninstall = "arapl_customization.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "arapl_customization.utils.before_app_install"
# after_app_install = "arapl_customization.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "arapl_customization.utils.before_app_uninstall"
# after_app_uninstall = "arapl_customization.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "arapl_customization.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# DocType Class
# ---------------
# Override standard doctype classes

# override_doctype_class = {
# 	"ToDo": "custom_app.overrides.CustomToDo"
# }

# Document Events
# ---------------
# Hook on document methods and events

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }

doc_events = {
	"Budget": {
		# Budget Control: a Budget with submitted Budget Revisions cannot be cancelled
		"before_cancel": "arapl_customization.budget_control.budget_hooks.block_cancel_if_revised",
		# ERPNext's PO / MR budget stop counts provisionally received PO lines twice; while
		# ARAPL's own check is on, set those Budget actions to Ignore (po_mr_check.py)
		"validate": "arapl_customization.budget_control.po_mr_check.set_po_mr_actions_to_ignore",
		"before_update_after_submit": "arapl_customization.budget_control.po_mr_check.set_po_mr_actions_to_ignore",
	},
	"Accounts Settings": {
		"on_update": "arapl_customization.budget_control.po_mr_check.on_accounts_settings_update",
	},
	"Purchase Order": {
		# Block PO submit / Update Items if total PO booking goes over 100% of the Budget
		"before_submit": "arapl_customization.budget_check.validate_po_budget",
		"before_update_after_submit": "arapl_customization.budget_check.validate_po_budget",
	},
	"Material Request": {
		"before_validate": "arapl_customization.budget_check.validate_mr_rate",
		# Same 100% cap for Purchase-type Material Requests (POs + pending MRs + this MR)
		"before_submit": "arapl_customization.budget_check.validate_mr_budget",
		"before_update_after_submit": "arapl_customization.budget_check.validate_mr_budget",
	},
}

# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"arapl_customization.tasks.all"
# 	],
# 	"daily": [
# 		"arapl_customization.tasks.daily"
# 	],
# 	"hourly": [
# 		"arapl_customization.tasks.hourly"
# 	],
# 	"weekly": [
# 		"arapl_customization.tasks.weekly"
# 	],
# 	"monthly": [
# 		"arapl_customization.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "arapl_customization.install.before_tests"

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "arapl_customization.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "arapl_customization.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["arapl_customization.utils.before_request"]
# after_request = ["arapl_customization.utils.after_request"]

# Job Events
# ----------
# before_job = ["arapl_customization.utils.before_job"]
# after_job = ["arapl_customization.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"arapl_customization.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Fixtures
# ------------------
fixtures = [
	{"dt": "Report", "filters": [["name", "=", "Purchase Order Pivot Summary"]]},
	{
		# Accounts Settings toggle that switches the PO / MR budget check on and off
		"dt": "Custom Field",
		"filters": [["name", "=", "Accounts Settings-custom_enable_po_budget_validation"]],
	},
	{
		# Budget Control: original amount and revision totals on each Budget Account row
		"dt": "Custom Field",
		"filters": [
			[
				"name",
				"in",
				[
					"Budget Account-custom_original_amount",
					"Budget Account-custom_total_increase",
					"Budget Account-custom_total_reduction",
				],
			]
		],
	},
]
