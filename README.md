
***

# 🏢 HR & Payroll Management System

[![Python](https://img.shields.io/badge/Python-3.8+-blue.svg?logo=python&logoColor=white)](#) 
[![Flask](https://img.shields.io/badge/Framework-Flask-black.svg?logo=flask&logoColor=white)](#)
[![Bootstrap](https://img.shields.io/badge/UI-Bootstrap%205-7952b3.svg?logo=bootstrap&logoColor=white)](#)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](#)

> A lightweight, robust, and completely **file-based** web application for managing employee master data, calculating complex monthly payrolls, and generating automated Excel reports and PDF payslips. 

Requires **zero database setup**—everything runs seamlessly out-of-the-box using local CSV databases and an INI configuration file. Perfect for small-to-medium enterprises (SMEs) looking for a fast, offline-capable, and private payroll solution.

---

## 📑 Table of Contents
1. [✨ Key Features](#-key-features)
2. [📸 Screenshot Gallery](#-screenshot-gallery)
3. [💻 Technology Stack](#-technology-stack)
4. [🚀 Installation & Setup](#-installation--setup)
5. [📖 Comprehensive Usage Guide](#-comprehensive-usage-guide)
6. [📂 Folder Structure](#-folder-structure)
7. [🛡️ Security & Deployment](#️-security--deployment)

---

## ✨ Key Features

### 🏢 Deep Organizational Hierarchy
Organize your workforce logically. Filter, view, and process salaries based on a strict hierarchy: **Branch ➔ Department ➔ Designation (Post)**. 

### 🧮 Smart & Automated Salary Calculation
Handles both **Monthly** and **Daily Wage** payment structures. Automatically calculates:
*   Pro-rated Basic, HRA, and Allowances based on actual days worked.
*   Overtime (OT) payouts based on base salary logic.
*   **Statutory Deductions:** Provident Fund (PF) and Employee State Insurance (ESI) strictly adhering to your configurable company percentages and gross caps.

### ⌨️ Clutter-Free Data Entry View
Inputting monthly data for hundreds of employees can be overwhelming. This app features a **nested tree accordion view**. Open only the Branch and Department you are currently working on. Features **Live Calculation**—see Net Pay update the moment you type in OT hours or Advances.

### 📄 Comprehensive Automated Reporting
Generate locked, finalized salary batches. From these batches, instantly create:
*   **Detailed Salary Registers:** Export perfectly formatted `.xlsx` files with Sub-totals for every department and Grand Totals.
*   **Bank Transfer Sheets:** Auto-generate Excel files containing only Net Pay and Bank Account/IFSC details for easy bulk bank uploads.
*   **PDF Payslips:** Instantly generate professional, printable PDF payslips featuring the company logo/address and "Amount in Words" text.

---

## 📸 Screenshot Gallery

*(Replace the placeholder image paths with actual images. For best results, save your screenshots in a `docs/` or `assets/` folder in your repository).*

<div align="center">

### 📊 1. Interactive Dashboard
*Track net payouts over the last 12 months, and instantly view your active workforce statistics.*<br>
<img src="docs/dashboard-placeholder.png" width="800" alt="Dashboard View" style="border: 1px solid #ddd; border-radius: 8px; margin-bottom: 20px;" />

### 👥 2. Employee Master Data
*Manage personal info (including Father/Husband name), statutory numbers, and bank details.*<br>
<img src="docs/employee-list-placeholder.png" width="800" alt="Employee Management" style="border: 1px solid #ddd; border-radius: 8px; margin-bottom: 20px;" />

### 📂 3. Nested Data Entry
*Clean, logical grouping by Branch > Department > Designation. Prevents screen clutter!*<br>
<img src="docs/data-entry-placeholder.png" width="800" alt="Data Entry View" style="border: 1px solid #ddd; border-radius: 8px; margin-bottom: 20px;" />

### 🖨️ 4. Automated PDF Payslips
*One-click generation of beautifully formatted PDF payslips.*<br>
<img src="docs/payslip-placeholder.png" width="600" alt="PDF Payslip" style="border: 1px solid #ddd; border-radius: 8px; margin-bottom: 20px;" />

</div>

---

## 💻 Technology Stack

| **Category** | **Technologies Used** |
| :--- | :--- |
| **Backend Framework** | Python 3.8+, Flask |
| **Data Engine** | Pandas (Aggregation, merging, manipulation) |
| **Document Generation** | OpenPyXL (Excel), FPDF2 (PDF generation) |
| **Frontend UI** | HTML5, CSS3, Bootstrap 5 |
| **Frontend Logic** | JavaScript, jQuery, AJAX |
| **Data Visualization** | Chart.js, DataTables |

---

## 🚀 Installation & Setup

Because this application relies on file-based storage, you can have it running in under 2 minutes. No SQL servers required!

### Step 1: Clone the Repository
```bash
git clone https://github.com/yourusername/hr-salary-portal.git
cd hr-salary-portal
```

### Step 2: Create a Virtual Environment (Highly Recommended)
Isolate your Python dependencies to prevent system conflicts.
```bash
# Create the environment
python -m venv venv

# Activate on Windows:
venv\Scripts\activate
# Activate on macOS/Linux:
source venv/bin/activate
```

### Step 3: Install Dependencies
```bash
pip install -r requirements.txt
```
*(Ensure your `requirements.txt` includes: `Flask`, `pandas`, `openpyxl`, `fpdf2`)*

### Step 4: Boot the Application
```bash
python app.py
```
> **Note:** On its very first run, the app will automatically build a `data/` directory and a default `config.ini` file for you.

### Step 5: Log In
Open your web browser and go to: **`http://localhost:5000`**

🔑 **Default Credentials:**
*   **Username:** `admin`
*   **Password:** `password`
*(Head directly to the "⚙️ Settings" button in the top right to change this immediately).*

---

## 📖 Comprehensive Usage Guide

The application follows a strict 4-step workflow to ensure data accuracy and prevent payroll errors.

### 🔹 Step 1: Manage Employees
1. Navigate to the **1. Employees** tab.
2. Click **Add New** to onboard an employee. 
    * *Tip: If a Branch, Department, or Designation doesn't exist, simply click the **"Add"** button next to the dropdown to create it dynamically.*
3. Use **Bulk Import** if transitioning from an old system. Download the CSV template, fill in your employee data, and upload it to import hundreds of records instantly.

### 🔹 Step 2: Monthly Data Entry
1. Navigate to the **2. Data Entry** tab. Select the **Month** and **Year**.
2. Unfold the accordions specific to the Branch and Department you are managing.
3. Input `Work Days`, `OT Hours`, `Bonus`, or `Advance Deductions`. 
4. **Live Preview:** Watch the Gross, Deductions, and Net Pay update in real-time.
5. **Bulk Actions:** Use the "Apply to Selected" toolbar to assign exactly 30 working days to a specific department in one click.
6. ⚠️ **Always click "Save Progress"** before leaving the page.

### 🔹 Step 3: Calculation & Lock
1. Once all data entry is triple-checked, go to **3. Calculation**.
2. Click the big red **Calculate & Generate Final Reports** button.
3. This process merges Master Data with Monthly Data, calculates final taxes/deductions, and generates an uneditable `.csv` archive for that specific month in the backend.

### 🔹 Step 4: View Reports & Distribute
1. Go to the **4. View Reports** tab.
2. Choose to view data by **Month**, **Quarter**, or **Year**.
3. Use the green/blue buttons to download:
    * **Register (XLSX):** A detailed sheet containing all columns, perfect for accounting.
    * **Bank File (XLSX):** A stripped-down sheet containing only Names, Account Numbers, IFSC codes, and Net Pay for the bank.
4. **Payslips:** To give an employee their payslip, return to the **Employees** tab, click their blue Profile button, look at their "Salary History", and click "Download Payslip".

---

## 📂 Folder Structure

```text
hr-salary-portal/
│
├── app.py                 # Core Flask routing, APIs, and PDF/Excel generation
├── config.ini             # Auto-generated: Stores credentials, tax rates, lists
│
├── data/                  # ⚠️ DYNAMIC DATA FOLDER (Backup this folder regularly!)
│   ├── employees.csv      # Main employee database
│   ├── monthly_data_...   # Temporary drafts for step 2 data entry
│   └── salary_report_...  # Finalized, locked payroll batches
│
├── static/                
│   ├── css/style.css      # UI overrides and custom styling
│   └── js/main.js         # Frontend engine (AJAX, DOM manipulation, charts)
│
└── templates/             
    ├── _base.html         # Jinja2 Base wrapper (Navbars, layouts)
    ├── index.html         # The primary 4-tab application interface
    ├── login.html         # Authentication screen
    └── modals.html        # Hidden HTML for popups (Profiles, Forms, Import)
```

---

## 🛡️ Security & Deployment

### Important Warning for Public Networks
This application was intentionally designed without a traditional SQL database to make it highly portable for local machines and internal office networks (Intranets).

Because all sensitive data (salaries, bank accounts, passwords) is stored in the `data/` folder and `config.ini` file:
> 🛑 **DO NOT run this app on a public web server without proper directory protection.** 

If deploying via a production server (like Nginx, Apache, or Gunicorn), ensure you explicitly block HTTP access to the `data/` folder and `.ini` files in your server configuration, or move the `DATA_FOLDER` outside the web root in `app.py`.

---

## 📜 License

This project is open-source and available under the [MIT License](LICENSE). You are free to modify, distribute, and use it for commercial or personal purposes.
