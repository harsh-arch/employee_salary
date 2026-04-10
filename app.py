import os
import pandas as pd
from flask import Flask, jsonify, render_template, request, send_from_directory, Response, session, redirect, url_for, flash
from datetime import datetime
import configparser
from functools import wraps
import logging
import glob
import io
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, Border, Side
from openpyxl.utils.dataframe import dataframe_to_rows
from openpyxl.utils import get_column_letter
from fpdf import FPDF
from fpdf.enums import XPos, YPos # CHANGED: Import for modern FPDF usage

# ==============================================================================
# --- App Initialization & Global Constants ---
# ==============================================================================
app = Flask(__name__, template_folder='templates', static_folder='static')
app.secret_key = os.urandom(24)

DATA_FOLDER = 'data'
CONFIG_FILE = 'config.ini'
EMPLOYEE_MASTER_FILE = os.path.join(DATA_FOLDER, 'employees.csv')

app.config['DATA_FOLDER'] = DATA_FOLDER
app.config['UPLOAD_FOLDER'] = os.path.join(DATA_FOLDER, 'uploads')

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# ==============================================================================
# --- Custom Number to Words Function ---
# ==============================================================================
def number_to_words(n):
    if n == 0:
        return "Zero"
    
    units = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine"]
    teens = ["", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen"]
    tens = ["", "Ten", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]
    thousands = ["", "Thousand", "Lakh", "Crore"]

    def convert_less_than_thousand(num):
        if num == 0:
            return ""
        if num < 10:
            return units[num]
        if num < 20:
            return teens[num - 10]
        if num < 100:
            return tens[num // 10] + " " + units[num % 10]
        return units[num // 100] + " Hundred " + convert_less_than_thousand(num % 100)

    num_str = str(int(n))
    if len(num_str) > 9:
        return "Number too large to convert"

    parts = []
    if len(num_str) > 7:
        parts.append((int(num_str[:-7]), thousands[3]))
        num_str = num_str[-7:]
    if len(num_str) > 5:
        parts.append((int(num_str[:-5]), thousands[2]))
        num_str = num_str[-5:]
    if len(num_str) > 3:
        parts.append((int(num_str[:-3]), thousands[1]))
        num_str = num_str[-3:]
    if int(num_str) > 0:
        parts.append((int(num_str), thousands[0]))
    
    words = []
    for val, name in parts:
        if val > 0:
            words.append(convert_less_than_thousand(val).strip() + " " + name)
    
    return " ".join(words).strip()


# ==============================================================================
# --- Core Setup, Config, & Calculation ---
# ==============================================================================

def init_config():
    config = configparser.ConfigParser()
    is_valid = False
    if os.path.exists(CONFIG_FILE):
        try:
            config.read(CONFIG_FILE)
            config.get('credentials', 'username')
            config.getfloat('salary_settings', 'pf_rate')
            is_valid = True
        except (configparser.Error, ValueError, KeyError):
            is_valid = False
    if not is_valid:
        if os.path.exists(CONFIG_FILE):
            os.remove(CONFIG_FILE)
        config = configparser.ConfigParser()
        config['credentials'] = {'username': 'admin', 'password': 'password'}
        config['company_details'] = {'name': 'Your Company Name', 'address_line1': '123 Business Rd.', 'address_line2': 'Business City, 12345'}
        config['salary_settings'] = {'pf_rate': '12.0', 'esi_employee_rate': '0.75', 'esi_employer_rate': '3.25', 'esi_gross_cap': '21000'}
        config['designations'] = {'list': 'Manager,Developer,Accountant,HR Executive,Salesperson'}
        config['banks'] = {'list': 'State Bank of India,HDFC Bank,ICICI Bank,Axis Bank,Punjab National Bank'}
        with open(CONFIG_FILE, 'w') as configfile: config.write(configfile)
        logging.info(f"'{CONFIG_FILE}' created with default settings.")

def read_config():
    config = configparser.ConfigParser()
    config.read(CONFIG_FILE)
    return config

def ensure_data_files_exist():
    for folder in [DATA_FOLDER, app.config['UPLOAD_FOLDER']]:
        if not os.path.exists(folder): os.makedirs(folder)
    required_columns = ['EmployeeID','Name','FatherHusbandName','DOJ','DOB','UAN','AadharNo','PAN','Branch','Designation','BasicSalary','HRA','ConveyanceAllowance','OtherAllowances','BankAccountNo','BankName','IFSCCode','PF_Enabled','ESI_Enabled','Status','SalaryType','DailyWage']
    if not os.path.exists(EMPLOYEE_MASTER_FILE):
        pd.DataFrame(columns=required_columns).to_csv(EMPLOYEE_MASTER_FILE, index=False)

def read_employee_data():
    try: return pd.read_csv(EMPLOYEE_MASTER_FILE, dtype=str).fillna('')
    except (pd.errors.EmptyDataError, FileNotFoundError): return pd.DataFrame()

def safe_float(value, default=0.0):
    try:
        return float(value)
    except (ValueError, TypeError):
        return default

def calculate_single_salary(emp_details, monthly_inputs, config):
    total_days = safe_float(monthly_inputs.get('TotalDaysInMonth'), 30)
    work_days = safe_float(monthly_inputs.get('WorkingDays'), 0)
    ot_hours = safe_float(monthly_inputs.get('OT_Hours'), 0)
    bonus = safe_float(monthly_inputs.get('Bonus'), 0)
    advance = safe_float(monthly_inputs.get('Advance'), 0)
    
    salary_type = emp_details.get('SalaryType', 'Monthly')
    pro_rated_basic, pro_rated_hra, pro_rated_conveyance, pro_rated_other = 0, 0, 0, 0
    
    if salary_type == 'Daily':
        daily_wage = safe_float(emp_details.get('DailyWage'), 0)
        gross_earnings_base = daily_wage * work_days
        pro_rated_basic = gross_earnings_base
    else:
        basic = safe_float(emp_details.get('BasicSalary'), 0)
        hra = safe_float(emp_details.get('HRA'), 0)
        conveyance = safe_float(emp_details.get('ConveyanceAllowance'), 0)
        other = safe_float(emp_details.get('OtherAllowances'), 0)
        if total_days > 0:
            pro_rated_basic = (basic / total_days) * work_days
            pro_rated_hra = (hra / total_days) * work_days
            pro_rated_conveyance = (conveyance / total_days) * work_days
            pro_rated_other = (other / total_days) * work_days
        gross_earnings_base = pro_rated_basic + pro_rated_hra + pro_rated_conveyance + pro_rated_other
        
    ot_pay_basic = safe_float(emp_details.get('BasicSalary'), 0)
    ot_daily_rate = (ot_pay_basic / total_days) if total_days > 0 else 0
    ot_pay = (ot_daily_rate / 8) * 2 * ot_hours if ot_daily_rate > 0 else 0
    gross_earnings = gross_earnings_base + ot_pay + bonus
    
    pf_rate = config.getfloat('salary_settings', 'pf_rate') / 100
    esi_rate = config.getfloat('salary_settings', 'esi_employee_rate') / 100
    esi_cap = config.getfloat('salary_settings', 'esi_gross_cap')
    
    pf_base_for_calc = pro_rated_basic if salary_type == 'Monthly' else gross_earnings_base
    pf_deduction = pf_base_for_calc * pf_rate if str(emp_details.get('PF_Enabled')).lower() == 'true' else 0
    esi_deduction = gross_earnings * esi_rate if str(emp_details.get('ESI_Enabled')).lower() == 'true' and gross_earnings <= esi_cap else 0
    
    total_deductions = pf_deduction + esi_deduction + advance
    net_salary = gross_earnings - total_deductions
    
    return {'EmployeeID': emp_details.get('EmployeeID'), 'Name': emp_details.get('Name'), 'Designation': emp_details.get('Designation', 'N/A'), 'WorkingDays': work_days, 'BillingDaysInMonth': total_days, 'MonthlyBasic': round(pro_rated_basic, 2), 'HRA': round(pro_rated_hra, 2), 'ConveyanceAllowance': round(pro_rated_conveyance, 2), 'OtherAllowances': round(pro_rated_other, 2), 'OT_Pay': round(ot_pay, 2), 'Bonus': round(bonus, 2), 'GrossEarnings': round(gross_earnings, 2), 'PF_Deduction': round(pf_deduction, 2), 'ESI_Deduction': round(esi_deduction, 2), 'AdvanceDeduction': round(advance, 2), 'TotalDeductions': round(total_deductions, 2), 'NetSalary': round(net_salary, 2)}
        
# ==============================================================================
# --- Authentication & Basic Routes ---
# ==============================================================================
        
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'logged_in' not in session: return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'logged_in' in session: return redirect(url_for('index'))
    if request.method == 'POST':
        config = read_config()
        if (request.form['username'] == config.get('credentials', 'username') and request.form['password'] == config.get('credentials', 'password')):
            session['logged_in'] = True
            return redirect(url_for('index'))
        else:
            flash('Invalid credentials. Please try again.', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('logged_in', None)
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

@app.route('/')
@login_required
def index(): return render_template('index.html')

@app.route('/download/<filename>')
@login_required
def download_file(filename):
    if filename != 'employees.csv':
        return "File not found.", 404
    return send_from_directory(app.config['DATA_FOLDER'], filename, as_attachment=True)


# ==============================================================================
# --- API Routes ---
# ==============================================================================
        
@app.route('/api/employees', methods=['GET'])
@login_required
def get_employees(): return jsonify(read_employee_data().to_dict(orient='records'))

@app.route('/api/employee/<emp_id>', methods=['DELETE'])
@login_required
def delete_employee(emp_id):
    df = read_employee_data()
    df = df[df['EmployeeID'] != emp_id]
    df.to_csv(EMPLOYEE_MASTER_FILE, index=False)
    return jsonify({'status': 'success', 'message': f'Employee ID {emp_id} has been deleted.'})

@app.route('/api/employee', methods=['POST', 'PUT'])
@login_required
def manage_employee():
    df = read_employee_data()
    data = request.json
    for field in ['BasicSalary', 'HRA', 'ConveyanceAllowance', 'OtherAllowances', 'DailyWage']:
        data[field] = data.get(field) or '0'
    if request.method == 'POST':
        numeric_ids = pd.to_numeric(df['EmployeeID'], errors='coerce').dropna()
        last_id = 0 if numeric_ids.empty else int(numeric_ids.max())
        data['EmployeeID'] = str(last_id + 1)
        new_employee = pd.DataFrame([data])
        updated_df = pd.concat([df, new_employee], ignore_index=True)
        updated_df.to_csv(EMPLOYEE_MASTER_FILE, index=False)
        return jsonify({'status': 'success', 'message': f"Employee {data.get('Name')} added."})
    elif request.method == 'PUT':
        idx = df.index[df['EmployeeID'] == str(data.get('EmployeeID'))].tolist()[0]
        for key, value in data.items():
            if key in df.columns: df.loc[idx, key] = str(value)
        df.to_csv(EMPLOYEE_MASTER_FILE, index=False)
        return jsonify({'status': 'success', 'message': 'Employee updated.'})

@app.route('/api/employee_profile/<emp_id>')
@login_required
def get_employee_profile(emp_id):
    emp_master = read_employee_data()
    emp_details_series = emp_master[emp_master['EmployeeID'] == emp_id]
    if emp_details_series.empty: return jsonify({'error': 'Employee not found'}), 404
    emp_details = emp_details_series.iloc[0].to_dict()
    history = []
    report_files = glob.glob(os.path.join(DATA_FOLDER, 'salary_report_*.csv'))
    for report_file in sorted(report_files, reverse=True):
        try:
            year, month = map(int, os.path.basename(report_file).replace('salary_report_', '').replace('.csv', '').split('_'))
            report_df = pd.read_csv(report_file, dtype={'EmployeeID': str})
            emp_record = report_df[report_df['EmployeeID'] == emp_id]
            if not emp_record.empty:
                record = emp_record.iloc[0].to_dict()
                record['period'] = f"{datetime(year, month, 1).strftime('%B %Y')}"
                record['year'] = year
                record['month'] = month
                history.append(record)
        except Exception as e:
            logging.warning(f"Could not process report file {report_file}: {e}")
    return jsonify({'details': emp_details, 'history': history})

@app.route('/api/calculate_live_salary', methods=['POST'])
@login_required
def calculate_live_salary():
    data = request.json
    emp_details_df = read_employee_data()
    emp_details_df = emp_details_df[emp_details_df['EmployeeID'] == str(data.get('EmployeeID'))]
    if emp_details_df.empty: return jsonify({'error': 'Employee not found'}), 404
    combined_data = {**emp_details_df.iloc[0].to_dict(), **data}
    calculated_salary = calculate_single_salary(combined_data, combined_data, read_config())
    return jsonify({'gross': calculated_salary['GrossEarnings'], 'deductions': calculated_salary['TotalDeductions'], 'net': calculated_salary['NetSalary']})

@app.route('/api/monthly_data/<int:year>/<int:month>', methods=['GET'])
@login_required
def get_monthly_data(year, month):
    monthly_file = os.path.join(DATA_FOLDER, f"monthly_data_{year}_{month:02d}.csv")
    if os.path.exists(monthly_file): return jsonify(pd.read_csv(monthly_file, dtype=str).to_dict(orient='records'))
    return jsonify([])

@app.route('/api/monthly_data', methods=['POST'])
@login_required
def save_monthly_data():
    data = request.json
    monthly_file = os.path.join(DATA_FOLDER, f"monthly_data_{int(data['year'])}_{int(data['month']):02d}.csv")
    pd.DataFrame(data['employeeData']).to_csv(monthly_file, index=False)
    return jsonify({'status': 'success', 'message': 'Progress saved.'})

@app.route('/api/generate_salary', methods=['POST'])
@login_required
def generate_salary():
    data = request.json
    year, month, total_days = int(data.get('year')), int(data.get('month')), float(data.get('totalDaysInMonth') or 30)
    monthly_file = os.path.join(DATA_FOLDER, f"monthly_data_{year}_{month:02d}.csv")
    if not os.path.exists(monthly_file): return jsonify({'status': 'error', 'message': 'No data saved.'}), 400
    employees_df, monthly_df = read_employee_data(), pd.read_csv(monthly_file, dtype={'EmployeeID': str})
    merged_df = pd.merge(employees_df, monthly_df, on='EmployeeID', how='inner')
    config = read_config()
    results = [calculate_single_salary(emp, {**emp, 'TotalDaysInMonth': total_days}, config) for _, emp in merged_df.iterrows()]
    salary_df = pd.DataFrame(results)
    basename = f"salary_report_{year}_{month:02d}"
    salary_df.to_csv(os.path.join(DATA_FOLDER, f"{basename}.csv"), index=False)
    return jsonify({'status': 'success', 'message': 'Salary report generated.', 'basename': basename, 'results': salary_df.to_dict('records')})

@app.route('/api/dashboard_stats/<int:year>/<int:month>')
@login_required
def dashboard_stats(year, month):
    report_path = os.path.join(DATA_FOLDER, f"salary_report_{year}_{month:02d}.csv")
    emp_df = read_employee_data()
    stats = {'total_payout': 0, 'employee_count': 0, 'active_employees': int((emp_df['Status'] == 'Active').sum()), 'inactive_employees': int((emp_df['Status'] != 'Active').sum())}
    if os.path.exists(report_path):
        df = pd.read_csv(report_path)
        stats.update({'total_payout': float(df['NetSalary'].sum()), 'employee_count': int(len(df))})
    return jsonify(stats)

@app.route('/api/settings', methods=['GET', 'POST'])
@login_required
def manage_settings():
    config = read_config()
    if request.method == 'POST':
        data = request.json
        for section, fields in {'company_details': ['name', 'address_line1', 'address_line2'], 'salary_settings': ['pf_rate', 'esi_employee_rate', 'esi_gross_cap']}.items():
            for field in fields: config.set(section, field, str(data.get(field, '')))
        if data.get('new_password'): config.set('credentials', 'password', data.get('new_password'))
        with open(CONFIG_FILE, 'w') as configfile: config.write(configfile)
        return jsonify({'status': 'success', 'message': 'Settings updated.'})
    settings_data = {
        'name': config.get('company_details', 'name', fallback=''), 'address_line1': config.get('company_details', 'address_line1', fallback=''), 'address_line2': config.get('company_details', 'address_line2', fallback=''),
        'pf_rate': config.getfloat('salary_settings', 'pf_rate', fallback=0.0), 'esi_employee_rate': config.getfloat('salary_settings', 'esi_employee_rate', fallback=0.0), 'esi_gross_cap': config.getfloat('salary_settings', 'esi_gross_cap', fallback=0.0)
    }
    return jsonify(settings_data)

@app.route('/api/reports/available')
@login_required
def get_available_reports():
    report_files = glob.glob(os.path.join(DATA_FOLDER, 'salary_report_*.csv'))
    available = []
    for rf in sorted(report_files, reverse=True):
        try:
            year, month = map(int, os.path.basename(rf).replace('salary_report_', '').replace('.csv', '').split('_'))
            available.append({'year': year, 'month': month, 'text': f"{datetime(year, month, 1).strftime('%B %Y')}"})
        except (ValueError, IndexError): continue
    return jsonify(available)

def _get_aggregated_report_df(year, month_or_quarter_magic):
    months_to_load = []
    if month_or_quarter_magic == 0:  # Yearly
        months_to_load = list(range(1, 13))
    elif month_or_quarter_magic > 100:  # Quarterly
        quarter = month_or_quarter_magic - 100
        start_month = (quarter - 1) * 3 + 1
        months_to_load = list(range(start_month, start_month + 3))
    else:  # Monthly
        months_to_load = [month_or_quarter_magic]
    
    report_files = []
    for m in months_to_load:
        filepath = os.path.join(DATA_FOLDER, f"salary_report_{year}_{m:02d}.csv")
        if os.path.exists(filepath):
            report_files.append(filepath)
    
    if not report_files:
        return pd.DataFrame()

    # FIXED: Ensure EmployeeID is read as a string to prevent type clashes later
    df_list = [pd.read_csv(f, dtype={'EmployeeID': str}) for f in report_files]
    combined_df = pd.concat(df_list, ignore_index=True)
    
    if len(report_files) > 1:
        agg_cols = {col: 'sum' for col in combined_df.columns if 'Deduction' in col or 'Earning' in col or 'Pay' in col or 'Salary' in col or 'Days' in col}
        agg_cols['Name'] = 'first'
        agg_cols['Designation'] = 'first'
        aggregated_df = combined_df.groupby('EmployeeID').agg(agg_cols).reset_index()
        return aggregated_df
    else:
        return combined_df

@app.route('/api/report/<int:year>/<int:month>')
@login_required
def get_report_data(year, month):
    df = _get_aggregated_report_df(year, month)
    if df.empty:
        return jsonify({'status': 'error', 'message': 'Report not found.'}), 404
    df = df.fillna(0)
    return jsonify({'status': 'success', 'results': df.to_dict('records')})


@app.route('/api/designations', methods=['GET', 'POST'])
@login_required
def manage_designations(): return manage_config_list('designation')

@app.route('/api/banks', methods=['GET', 'POST'])
@login_required
def manage_banks(): return manage_config_list('bank')

def manage_config_list(list_type):
    config = read_config(); section = f'{list_type}s'
    if request.method == 'POST':
        new_item = request.json.get('item', '').strip()
        current_list = config.get(section, 'list', fallback='').split(',')
        current_list.append(new_item)
        config.set(section, 'list', ','.join(sorted(list(set(filter(None, current_list))))))
        with open(CONFIG_FILE, 'w') as configfile: config.write(configfile)
        return jsonify({'status': 'success', 'message': f'{list_type.capitalize()} added.'})
    items = config.get(section, 'list', fallback='').split(','); return jsonify([d.strip() for d in items if d.strip()])

@app.route('/api/dashboard/trends')
@login_required
def dashboard_trends():
    report_files = glob.glob(os.path.join(DATA_FOLDER, 'salary_report_*.csv'))
    trends = {}
    for rf in report_files:
        try:
            year, month = map(int, os.path.basename(rf).replace('salary_report_', '').replace('.csv', '').split('_'))
            period_key = f"{year}-{month:02d}"
            df = pd.read_csv(rf)
            trends[period_key] = df['NetSalary'].sum()
        except Exception:
            continue
    
    sorted_trends = sorted(trends.items())[-12:]
    labels = [datetime.strptime(p[0], "%Y-%m").strftime("%b %y") for p in sorted_trends]
    data = [p[1] for p in sorted_trends]
    
    return jsonify({'labels': labels, 'data': data})

@app.route('/api/import/employees', methods=['POST'])
@login_required
def import_employees():
    if 'employee_file' not in request.files:
        return jsonify({'status': 'error', 'message': 'No file part'}), 400
    file = request.files['employee_file']
    if file.filename == '':
        return jsonify({'status': 'error', 'message': 'No selected file'}), 400
    
    try:
        if file.filename.endswith('.csv'):
            import_df = pd.read_csv(file, dtype=str)
        elif file.filename.endswith(('.xls', '.xlsx')):
            import_df = pd.read_excel(file, dtype=str)
        else:
            return jsonify({'status': 'error', 'message': 'Unsupported file type'}), 400
        
        import_df = import_df.fillna('')

        master_df = read_employee_data()
        numeric_ids = pd.to_numeric(master_df['EmployeeID'], errors='coerce').dropna()
        last_id = 0 if numeric_ids.empty else int(numeric_ids.max())
        
        import_df['EmployeeID'] = range(last_id + 1, last_id + 1 + len(import_df))
        import_df['EmployeeID'] = import_df['EmployeeID'].astype(str)

        for col in master_df.columns:
            if col not in import_df.columns:
                default_value = 'Active' if col == 'Status' else ('Monthly' if col == 'SalaryType' else '')
                import_df[col] = default_value

        import_df = import_df[master_df.columns]
        updated_df = pd.concat([master_df, import_df], ignore_index=True)
        updated_df = updated_df.fillna('')
        updated_df.to_csv(EMPLOYEE_MASTER_FILE, index=False)
        
        return jsonify({'status': 'success', 'message': f'{len(import_df)} employees imported successfully.'})

    except Exception as e:
        logging.error(f"Bulk import failed: {e}")
        return jsonify({'status': 'error', 'message': f'An error occurred during import: {e}'}), 500

# ==============================================================================
# --- Advanced Excel and PDF Export Routes ---
# ==============================================================================
# FIXED: This function is rewritten to be robust against merged cells.
def _apply_excel_styles(ws, company_name, report_title):
    # Header
    ws.merge_cells('A1:J1') # Expanded width for more columns
    ws['A1'] = company_name
    ws['A1'].font = Font(bold=True, size=16)
    ws['A1'].alignment = Alignment(horizontal='center')
    ws.merge_cells('A2:J2')
    ws['A2'] = report_title
    ws['A2'].font = Font(italic=True, size=12)
    ws['A2'].alignment = Alignment(horizontal='center')
    
    # Auto-fit columns (robust method)
    for col_idx, column in enumerate(ws.columns, 1):
        max_length = 0
        # Start from row 3 to skip merged headers
        for cell in column:
            if cell.row < 3:
                continue
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        adjusted_width = (max_length + 2)
        ws.column_dimensions[get_column_letter(col_idx)].width = adjusted_width

@app.route('/export/employees/excel')
@login_required
def export_employees_excel():
    df = read_employee_data()
    df_sorted = df.sort_values(by=['Designation', 'Name'])
    
    wb = Workbook()
    ws = wb.active
    ws.title = "Employee Master"
    
    config = read_config()
    company_name = config.get('company_details', 'name', fallback='Your Company')
    
    # Apply styles *after* data is written for robustness
    # ws.append([]) # Spacer row
    
    current_designation = None
    header_written = False
    
    # Write main headers first
    ws.append(list(df.columns))
    header_row = ws[ws.max_row]
    for cell in header_row:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal='center')
    
    for _, row in df_sorted.iterrows():
        if row['Designation'] != current_designation:
            current_designation = row['Designation']
            ws.append([]) # Spacer before designation row
            designation_cell = ws.cell(row=ws.max_row, column=1, value=f"Designation: {current_designation}")
            designation_cell.font = Font(bold=True)
            ws.merge_cells(start_row=ws.max_row, start_column=1, end_row=ws.max_row, end_column=len(df.columns))
            
        ws.append(list(row))

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    
    return Response(output, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                    headers={'Content-Disposition': 'attachment;filename=employee_master.xlsx'})

@app.route('/export/report/excel/<int:year>/<int:month>')
@login_required
def export_report_excel(year, month):
    df = _get_aggregated_report_df(year, month)
    if df.empty: return "Report not found", 404

    df = df.fillna(0)
    df['Designation'] = df['Designation'].fillna('Uncategorized')
    df_sorted = df.sort_values(by=['Designation', 'Name'])
    
    wb = Workbook()
    ws = wb.active
    
    config = read_config()
    company_name = config.get('company_details', 'name', fallback='Your Company')
    
    period_str = f"Year {year}"
    if month > 100:
        period_str = f"Quarter {month-100}, {year}"
    elif month > 0:
        period_str = datetime(year, month, 1).strftime('%B %Y')
    
    ws.title = f"Salary Register {period_str}"

    headers = ['Name', 'Days', 'Basic', 'HRA', 'Gross', 'PF', 'ESI', 'Adv.', 'Total Ded.', 'Net Pay']
    display_cols = ['Name', 'WorkingDays', 'MonthlyBasic', 'HRA', 'GrossEarnings', 'PF_Deduction', 'ESI_Deduction', 'AdvanceDeduction', 'TotalDeductions', 'NetSalary']
    
    grand_totals = df[[col for col in display_cols if col != 'Name']].sum()
    grand_totals['Name'] = 'GRAND TOTAL'
    
    current_designation = None
    
    # Insert title rows
    ws.append([company_name])
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(headers))
    ws['A1'].font = Font(bold=True, size=16)
    ws['A1'].alignment = Alignment(horizontal='center')
    
    ws.append([f"Salary Register for {period_str}"])
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=len(headers))
    ws['A2'].font = Font(italic=True, size=12)
    ws['A2'].alignment = Alignment(horizontal='center')
    ws.append([]) # Spacer

    for _, row in df_sorted.iterrows():
        if row['Designation'] != current_designation:
            if current_designation is not None:
                sub_df = df[df['Designation'] == current_designation]
                sub_totals = sub_df[[col for col in display_cols if col != 'Name']].sum()
                sub_totals_row = ['SUB TOTAL'] + [f"{val:,.2f}" for val in sub_totals]
                ws.append(sub_totals_row)
                for cell in ws[ws.max_row]: cell.font = Font(bold=True)
            
            current_designation = row['Designation']
            ws.append([])
            designation_cell = ws.cell(row=ws.max_row, column=1, value=f"Designation: {current_designation}")
            designation_cell.font = Font(bold=True)
            ws.merge_cells(start_row=ws.max_row, start_column=1, end_row=ws.max_row, end_column=len(headers))
            
            header_row = ws.append(headers)
            for cell in ws[ws.max_row]:
                cell.font = Font(bold=True)
                cell.alignment = Alignment(horizontal='center')


        data_row = [row.get(col, '') for col in display_cols]
        ws.append(data_row[0:1] + [f"{val:,.2f}" if isinstance(val, (int, float)) else val for val in data_row[1:]])
    
    if current_designation is not None:
        sub_df = df[df['Designation'] == current_designation]
        sub_totals = sub_df[[col for col in display_cols if col != 'Name']].sum()
        sub_totals_row = ['SUB TOTAL'] + [f"{val:,.2f}" for val in sub_totals]
        ws.append(sub_totals_row)
        for cell in ws[ws.max_row]: cell.font = Font(bold=True)
            
    ws.append([])
    grand_total_row = ['GRAND TOTAL'] + [f"{val:,.2f}" for val in grand_totals]
    ws.append(grand_total_row)
    for cell in ws[ws.max_row]: cell.font = Font(bold=True, size=14)

    # FIXED: Apply auto-fit after all data is written
    for column in ws.columns:
        max_length = 0
        column_letter = get_column_letter(column[0].column)
        for cell in column:
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        adjusted_width = (max_length + 2)
        ws.column_dimensions[column_letter].width = adjusted_width

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    filename = f"Salary_Register_{year}_{month:02d}.xlsx"
    return Response(output, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', headers={'Content-Disposition': f'attachment;filename={filename}'})

@app.route('/export/bank_report/excel/<int:year>/<int:month>')
@login_required
def export_bank_report(year, month):
    report_df = _get_aggregated_report_df(year, month)
    if report_df.empty: return "Report not found", 404

    master_df = read_employee_data()
    
    # FIXED: Ensure 'EmployeeID' columns in both dataframes are of the same type (string) before merging.
    report_df['EmployeeID'] = report_df['EmployeeID'].astype(str)
    master_df['EmployeeID'] = master_df['EmployeeID'].astype(str)
    
    merged_df = pd.merge(report_df, master_df[['EmployeeID', 'BankAccountNo', 'IFSCCode']], on='EmployeeID')
    
    bank_df = merged_df[['Name', 'NetSalary', 'BankAccountNo', 'IFSCCode']]
    
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        bank_df.to_excel(writer, index=False, sheet_name='Bank Transfer')
    output.seek(0)
    
    filename = f"Bank_Transfer_{year}_{month:02d}.xlsx"
    return Response(output, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', headers={'Content-Disposition': f'attachment;filename={filename}'})

class PDF(FPDF):
    def __init__(self, company_config, period):
        super().__init__()
        self.company_config = company_config
        self.period = period
    
    def header(self):
        self.set_font('Helvetica', 'B', 16)
        # CHANGED: Using new_x and new_y to avoid DeprecationWarning
        self.cell(0, 10, self.company_config.get('name'), align='C', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_font('Helvetica', '', 10)
        self.cell(0, 5, self.company_config.get('address_line1'), align='C', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.cell(0, 5, self.company_config.get('address_line2'), align='C', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_font('Helvetica', 'B', 12)
        self.cell(0, 10, f'Payslip for {self.period}', align='C', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(5)

    def footer(self):
        self.set_y(-15)
        self.set_font('Helvetica', 'I', 8)
        # CHANGED: Using new_x and new_y to avoid DeprecationWarning
        self.cell(0, 10, f'Page {self.page_no()}', align='C', new_x=XPos.RIGHT, new_y=YPos.TOP)

@app.route('/api/payslip/<int:year>/<int:month>/<emp_id>')
@login_required
def generate_payslip(year, month, emp_id):
    report_path = os.path.join(DATA_FOLDER, f"salary_report_{year}_{month:02d}.csv")
    if not os.path.exists(report_path): return "Salary data not found", 404

    salary_df = pd.read_csv(report_path, dtype={'EmployeeID': str})
    emp_salary = salary_df[salary_df['EmployeeID'] == emp_id]
    if emp_salary.empty: return "Employee salary record not found", 404
    
    master_df = read_employee_data()
    emp_details = master_df[master_df['EmployeeID'] == emp_id]
    if emp_details.empty: return "Employee master record not found", 404

    emp_s = emp_salary.iloc[0]
    emp_d = emp_details.iloc[0]
    config = read_config()
    
    period_str = datetime(year, month, 1).strftime('%B %Y')
    pdf = PDF(config['company_details'], period_str)
    pdf.add_page()
    
    pdf.set_font('Helvetica', 'B', 10)
    pdf.cell(0, 6, 'Employee Information', border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT, align='C')
    details = [
        ('Employee ID', emp_d.get('EmployeeID', '')), ('Name', emp_d.get('Name', '')),
        ('Designation', emp_d.get('Designation', '')), ('Date of Joining', emp_d.get('DOJ', '')),
        ('Bank Name', emp_d.get('BankName', '')), ('Account No', emp_d.get('BankAccountNo', '')),
        ('PAN', emp_d.get('PAN', '')), ('UAN', emp_d.get('UAN', ''))
    ]
    pdf.set_font('Helvetica', '', 10)
    for i in range(0, len(details), 2):
        pdf.cell(45, 6, details[i][0], border='L')
        pdf.cell(50, 6, f": {details[i][1]}", border='R')
        if i + 1 < len(details):
            pdf.cell(45, 6, details[i+1][0], border='L')
            pdf.cell(50, 6, f": {details[i+1][1]}", border='R', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        else:
            pdf.ln()
    pdf.cell(190, 0, '', 'T', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(8)
    
    earnings = [
        ('Basic Salary', safe_float(emp_s.get('MonthlyBasic'))), ('House Rent Allowance', safe_float(emp_s.get('HRA'))),
        ('Conveyance Allowance', safe_float(emp_s.get('ConveyanceAllowance'))), ('Other Allowances', safe_float(emp_s.get('OtherAllowances'))),
        ('Overtime Pay', safe_float(emp_s.get('OT_Pay'))), ('Bonus', safe_float(emp_s.get('Bonus')))
    ]
    deductions = [
        ('Provident Fund (PF)', safe_float(emp_s.get('PF_Deduction'))), ('Employee State Insurance (ESI)', safe_float(emp_s.get('ESI_Deduction'))),
        ('Advance / Loan', safe_float(emp_s.get('AdvanceDeduction')))
    ]
    
    pdf.set_font('Helvetica', 'B', 10)
    pdf.cell(95, 6, 'Earnings', border=1, align='C')
    pdf.cell(95, 6, 'Deductions', border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT, align='C')
    pdf.cell(75, 6, 'Particulars', border='LB'); pdf.cell(20, 6, 'Amount', border='RB', align='R')
    pdf.cell(75, 6, 'Particulars', border='LB'); pdf.cell(20, 6, 'Amount', border='RB', align='R', new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_font('Helvetica', '', 10)
    max_rows = max(len(earnings), len(deductions))
    total_earnings = sum(item[1] for item in earnings)
    total_deductions = sum(item[1] for item in deductions)
    for i in range(max_rows):
        if i < len(earnings):
            pdf.cell(75, 6, earnings[i][0], border='L')
            pdf.cell(20, 6, f"{earnings[i][1]:,.2f}", border='R', align='R')
        else:
            pdf.cell(95, 6, '', border='LR')
        if i < len(deductions):
            pdf.cell(75, 6, deductions[i][0], border='L')
            pdf.cell(20, 6, f"{deductions[i][1]:,.2f}", border='R', align='R', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        else:
            pdf.cell(95, 6, '', border='LR', new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_font('Helvetica', 'B', 10)
    pdf.cell(75, 6, 'Total Earnings', border='LTB', align='R'); pdf.cell(20, 6, f"{total_earnings:,.2f}", border='RTB', align='R')
    pdf.cell(75, 6, 'Total Deductions', border='LTB', align='R'); pdf.cell(20, 6, f"{total_deductions:,.2f}", border='RTB', align='R', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(8)

    net_pay = safe_float(emp_s.get('NetSalary'))
    pdf.cell(130, 8, 'Net Salary Payable', border=1, align='R')
    pdf.cell(60, 8, f"Rs. {net_pay:,.2f}", border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT, align='R')
    
    net_pay_words = number_to_words(int(net_pay)) + " only."
    pdf.set_font('Helvetica', 'I', 10)
    pdf.cell(0, 8, f"(In Words: Rupees {net_pay_words})", border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT, align='L')
    
    pdf.ln(20)
    pdf.cell(0, 5, 'This is a computer-generated payslip and does not require a signature.', align='C', new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # FIXED: The .output() method already returns bytes. Do not .encode() it.
    return Response(pdf.output(), mimetype='application/pdf',
                    headers={'Content-Disposition': f'attachment;filename=Payslip_{emp_id}_{year}_{month}.pdf'})

# ==============================================================================
# --- Application Startup ---
# ==============================================================================
if __name__ == '__main__':
    init_config()
    ensure_data_files_exist()
    app.run(debug=True, port=5000)
