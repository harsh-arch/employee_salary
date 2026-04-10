$(document).ready(function() {
    // --- Globals & Initializers ---
    let allEmployeeData = []; let allAvailableReports = []; let salaryTrendChart = null;
    let employeeTable;
    const employeeFormModal = new bootstrap.Modal('#employeeFormModal');
    const employeeProfileModal = new bootstrap.Modal('#employeeProfileModal');
    const bulkImportModal = new bootstrap.Modal('#bulkImportModal');
    const settingsModal = new bootstrap.Modal('#settingsModal');
    const confirmModal = new bootstrap.Modal('#confirmModal');
    
    // --- Core Utility Functions ---
    const showAlert = (message, type = 'success') => {
        const alertEl = $(`<div class="alert alert-${type} alert-dismissible fade show" role="alert">${message}<button type="button" class="btn-close" data-bs-dismiss="alert"></button></div>`);
        $('#alert-container').append(alertEl);
        setTimeout(() => alertEl.alert('close'), 7000);
    };
    const formatCurrency = (val) => `₹ ${parseFloat(val || 0).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

    // --- Config and Form Population ---
    async function loadConfigList(listType, selectId, valueToSet = null) {
        try {
            const items = await(await fetch(`/api/${listType}s`)).json();
            const select = $(`#${selectId}`).empty();
            items.forEach(item => select.append(`<option value="${item}">${item}</option>`));
            if(valueToSet) select.val(valueToSet);
        } catch(e) { console.error(`Failed to load ${listType} list`, e); }
    }

    // --- Dashboard & Settings ---
    async function loadSettings() {
        try {
            const appSettings = await (await fetch('/api/settings')).json();
            $('#setting_name').val(appSettings.name);
            $('#setting_address_line1').val(appSettings.address_line1);
            $('#setting_address_line2').val(appSettings.address_line2);
            $('#setting_pf_rate').val(appSettings.pf_rate);
            $('#setting_esi_employee_rate').val(appSettings.esi_employee_rate);
            $('#setting_esi_gross_cap').val(appSettings.esi_gross_cap);
        } catch (e) { showAlert('Critical: Could not load app settings.', 'danger'); }
    }
    async function loadDashboardStats() {
        const year = $('#salaryYear').val(), month = $('#salaryMonth').val(); if (!year || !month) return;
        $('#dashboard-month-year').text(`- ${$('#salaryMonth option:selected').text()} ${year}`);
        try {
            const stats = await (await fetch(`/api/dashboard_stats/${year}/${month}`)).json();
            $('#dashboard-cards').html(`<div class="col-md-6 mb-3"><div class="card shadow-sm dashboard-card border-primary h-100"><div class="card-body"><h6 class="card-title text-primary">Total Net Payout</h6><p class="card-text">${formatCurrency(stats.total_payout)}</p></div></div></div><div class="col-md-6 mb-3"><div class="card shadow-sm dashboard-card border-info h-100"><div class="card-body"><h6 class="card-title text-info">Employees Processed</h6><p class="card-text">${stats.employee_count}</p></div></div></div><div class="col-md-6 mb-3"><div class="card shadow-sm dashboard-card border-success h-100"><div class="card-body"><h6 class="card-title text-success">Active Employees</h6><p class="card-text">${stats.active_employees}</p></div></div></div><div class="col-md-6 mb-3"><div class="card shadow-sm dashboard-card border-secondary h-100"><div class="card-body"><h6 class="card-title text-secondary">Inactive Employees</h6><p class="card-text">${stats.inactive_employees}</p></div></div></div>`);
        } catch (error) { console.error('Dashboard Error:', error); }
    }
    async function renderDashboardChart() {
        try {
            const trendData = await(await fetch('/api/dashboard/trends')).json();
            const ctx = document.getElementById('salaryTrendChart').getContext('2d');
            if(salaryTrendChart) { salaryTrendChart.destroy(); }
            salaryTrendChart = new Chart(ctx, {
                type: 'line',
                data: { labels: trendData.labels, datasets: [{ label: 'Total Payout', data: trendData.data, borderColor: 'rgb(75, 192, 192)', tension: 0.1, fill: false }] },
                options: { responsive: true, maintainAspectRatio: false, scales: { y: { beginAtZero: true, ticks: { callback: value => formatCurrency(value) } } }, plugins: { tooltip: { callbacks: { label: context => `${context.dataset.label}: ${formatCurrency(context.raw)}` } } } }
            });
        } catch (e) { console.error("Failed to render chart", e); }
    }
            
    // --- Employee Management ---
    async function openEmployeeForm(mode, empId = null) {
        const form = $('#employeeForm')[0];
        form.reset();
        $('#employeeFormModalLabel').text(mode === 'add' ? 'Add New Employee' : 'Edit Employee Details');
        $('[name="EmployeeID"]').val('');
        await Promise.all([loadConfigList('designation', 'designationSelect'), loadConfigList('bank', 'bankSelect')]);
        if(mode === 'edit') {
            const emp = allEmployeeData.find(e => String(e.EmployeeID) === String(empId));
            if(emp) {
                Object.keys(emp).forEach(key => {
                    const el = $(`[name="${key}"]`);
                    if(el.is(':checkbox')) { el.prop('checked', emp[key] === 'True' || emp[key] === true); }
                    else { el.val(emp[key]); }
                });
                $('#designationSelect').val(emp.Designation);
                $('#bankSelect').val(emp.BankName);
            }
        }
        $('#salaryTypeSelect').trigger('change'); // Ensure correct fields are shown
        employeeFormModal.show();
    }
    async function loadEmployeeData() {
        try {
            allEmployeeData = await (await fetch('/api/employees')).json();
            if ($.fn.DataTable.isDataTable('#employeeTable')) {
                employeeTable.clear().rows.add(allEmployeeData).draw();
            } else {
                employeeTable = $('#employeeTable').DataTable({
                    data: allEmployeeData,
                    columns: [
                        { data: 'EmployeeID' }, { data: 'Name' }, { data: 'Designation' }, { data: 'SalaryType' },
                        { data: 'Status', render: data => `<span class="badge bg-${data === 'Active' ? 'success' : 'secondary'}">${data || 'N/A'}</span>` },
                        { data: null, orderable: false, render: (data, type, row) => `<div class="btn-group"><button class="btn btn-sm btn-primary profile-btn" data-id="${row.EmployeeID}" title="View Profile"><i class="bi bi-person-lines-fill"></i></button><button class="btn btn-sm btn-info edit-btn" data-id="${row.EmployeeID}" title="Edit"><i class="bi bi-pencil"></i></button><button class="btn btn-sm btn-danger delete-btn" data-id="${row.EmployeeID}" data-name="${row.Name}" title="Delete"><i class="bi bi-trash"></i></button></div>` }
                    ],
                    responsive: true, pageLength: 10, order: [[0, 'desc']]
                });
            }
        } catch (error) { showAlert('Failed to load employee data.', 'danger'); }
    }
    async function openEmployeeProfile(empId) {
        const modalBody = $('#employeeProfileBody').html('<div class="text-center"><div class="spinner-border" role="status"></div></div>');
        employeeProfileModal.show();
        try {
            const data = await (await fetch(`/api/employee_profile/${empId}`)).json();
            const { details, history } = data;
            $('#employeeProfileModalLabel').text(`Profile: ${details.Name} (ID: ${details.EmployeeID})`);
            let historyRows = history.map(h => `<tr><td>${h.period}</td><td>${h.WorkingDays}</td><td>${formatCurrency(h.GrossEarnings)}</td><td>${formatCurrency(h.TotalDeductions)}</td><td>${formatCurrency(h.NetSalary)}</td><td><a href="/api/payslip/${h.year}/${h.month}/${empId}" target="_blank" class="btn btn-sm btn-danger"><i class="bi bi-file-earmark-pdf"></i> Payslip</a></td></tr>`).join('') || '<tr><td colspan="6" class="text-center">No salary history found.</td></tr>';
            modalBody.html(`<div class="row"><div class="col-md-6"><h5>Personal & Job Details</h5><hr class="mt-1"><dl class="profile-dl"><dt>Name</dt><dd>${details.Name||'N/A'}</dd><dt>Designation</dt><dd>${details.Designation||'N/A'}</dd><dt>DOJ / DOB</dt><dd>${details.DOJ||'N/A'} / ${details.DOB||'N/A'}</dd><dt>Status</dt><dd><span class="badge bg-${details.Status==='Active'?'success':'secondary'}">${details.Status}</span></dd></dl></div><div class="col-md-6"><h5>Bank & Statutory</h5><hr class="mt-1"><dl class="profile-dl"><dt>Bank</dt><dd>${details.BankName||'N/A'}</dd><dt>Account No</dt><dd>${details.BankAccountNo||'N/A'}</dd><dt>PAN / UAN</dt><dd>${details.PAN||'N/A'} / ${details.UAN||'N/A'}</dd></dl></div></div><h5 class="mt-4">Salary History</h5><hr class="mt-1"><div class="table-responsive" style="max-height: 300px;"><table class="table table-sm table-striped"><thead><tr><th>Period</th><th>Work Days</th><th>Gross Pay</th><th>Deductions</th><th>Net Pay</th><th>Action</th></tr></thead><tbody>${historyRows}</tbody></table></div>`);
        } catch(e) { modalBody.html(`<div class="alert alert-danger">Failed to load profile.</div>`); }
    }
            
    // --- Salary Processing ---
    function initializeMonthYearSelectors() { const months=["January","February","March","April","May","June","July","August","September","October","November","December"], now = new Date(), monthSelect = $('#salaryMonth'); months.forEach((m,i)=>{ monthSelect.append(`<option value="${i+1}" ${i===now.getMonth()?'selected':''}>${m}</option>`) }); const yearSelect = $('#salaryYear'); for(let y=now.getFullYear() + 1; y>=now.getFullYear()-5; y--) yearSelect.append(`<option value="${y}" ${y===now.getFullYear()?'selected':''}>${y}</option>`); }
    async function calculateRowSalary(tr) { const data = { EmployeeID: tr.data('id'), WorkingDays: tr.find('.work-days').val(), OT_Hours: tr.find('.ot-hours').val(), Bonus: tr.find('.bonus').val(), Advance: tr.find('.advance').val(), TotalDaysInMonth: $('#totalDaysInMonth').val() }; try { const response = await fetch('/api/calculate_live_salary', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(data)}); if (!response.ok) throw new Error('Calc failed'); const result = await response.json(); tr.find('.gross-val').text(formatCurrency(result.gross)); tr.find('.deduct-val').text(formatCurrency(result.deductions)); tr.find('.net-val').text(formatCurrency(result.net)); } catch (e) { tr.find('.net-val').text('Error'); } }
    async function loadSalaryDataEntry() { const year = $('#salaryYear').val(), month = $('#salaryMonth').val(); if (!year || !month) return; const monthlyData = await(await fetch(`/api/monthly_data/${year}/${month}`)).json(); const activeEmployees = allEmployeeData.filter(emp => emp.Status === 'Active'); const designations = [...new Set(activeEmployees.map(e => e.Designation || 'Uncategorized'))].sort(); const accordion = $('#salary-data-accordion').empty(); if (designations.length === 0) { accordion.html('<p class="text-center p-3">No active employees found.</p>'); return; } designations.forEach(designation => { const designationId = `data-${designation.replace(/\\W/g, '')}`; const employeesInGroup = activeEmployees.filter(e => (e.Designation || 'Uncategorized') === designation); let tableRows = employeesInGroup.map(emp => { const saved = monthlyData.find(d => String(d.EmployeeID) === String(emp.EmployeeID)) || {}; return `<tr data-id="${emp.EmployeeID}"><td><input type="checkbox" class="row-select-checkbox form-check-input"></td><td class="name-col">${emp.Name} (${emp.SalaryType ? emp.SalaryType.substring(0,1) : 'M'})</td><td><input type="number" class="form-control form-control-sm work-days" value="${saved.WorkingDays || $('#totalDaysInMonth').val()}"></td><td><input type="number" class="form-control form-control-sm ot-hours" value="${saved.OT_Hours || 0}"></td><td><input type="number" class="form-control form-control-sm bonus" value="${saved.Bonus || 0}"></td><td><input type="number" class="form-control form-control-sm advance" value="${saved.Advance || 0}"></td><td class="gross-val calculated-field"></td><td class="deduct-val calculated-field"></td><td class="net-val net-pay-field"></td></tr>`; }).join(''); accordion.append(`<div class="accordion-item"><h2 class="accordion-header"><button class="accordion-button" type="button" data-bs-toggle="collapse" data-bs-target="#${designationId}">${designation} (${employeesInGroup.length})</button></h2><div id="${designationId}" class="accordion-collapse collapse show" data-bs-parent="#salary-data-accordion"><div class="accordion-body p-0"><div class="table-responsive"><table class="table table-striped table-sm salary-table"><thead><tr><th><input type="checkbox" class="form-check-input group-select-checkbox"></th><th>Name (Type)</th><th>Work Days</th><th>OT(Hrs)</th><th>Bonus</th><th>Advance</th><th>Gross</th><th>Deduct.</th><th>Net Pay</th></tr></thead><tbody>${tableRows}</tbody></table></div></div></div></div>`); }); $('#salary-data-accordion tbody tr').each(function() { calculateRowSalary($(this)); }); }
    
    // --- Report Rendering & Loading ---
    function renderReport(results, periodText) {
        $('#report-placeholder').hide();
        $('#report-download-links-final').html(`<div class="alert alert-success"><strong>Report for ${periodText} is loaded.</strong></div>`);
        const designations = [...new Set(results.map(e => e.Designation || 'Uncategorized'))].sort();
        const accordion = $('#salary-reports-accordion').empty();
        if (results.length === 0) { accordion.html('<p class="text-center p-3">No data found in this report.</p>'); return; }
        const numericCols = ['WorkingDays', 'MonthlyBasic', 'HRA', 'GrossEarnings', 'PF_Deduction', 'ESI_Deduction', 'AdvanceDeduction', 'TotalDeductions', 'NetSalary'];
        const grandTotal = numericCols.reduce((acc, col) => ({...acc, [col]: 0}), {});
        designations.forEach(designation => {
            const employeesInGroup = results.filter(e => (e.Designation || 'Uncategorized') === designation);
            const totals = numericCols.reduce((acc, col) => { acc[col] = employeesInGroup.reduce((sum, emp) => sum + (parseFloat(emp[col]) || 0), 0); return acc; }, {});
            for(const key in grandTotal) { grandTotal[key] += totals[key]; }
            let tableRows = employeesInGroup.map(emp => `<tr><td class="name-col">${emp.Name} (ID: ${emp.EmployeeID})</td>${numericCols.map(col => `<td>${formatCurrency(emp[col])}</td>`).join('').replace('<td>₹', '<td>').replace('</td>', '</td>')}</tr>`).join('');
            accordion.append(`<div class="accordion-item"><h2 class="accordion-header"><button class="accordion-button" type="button" data-bs-toggle="collapse" data-bs-target="#report-${designation.replace(/\\W/g, '')}">${designation} (${employeesInGroup.length})</button></h2><div id="report-${designation.replace(/\\W/g, '')}" class="accordion-collapse collapse show" data-bs-parent="#salary-reports-accordion"><div class="accordion-body p-0"><div class="table-responsive"><table class="table table-bordered table-sm report-table"><thead><tr><th class="name-col">Name</th><th>Days</th><th>Basic</th><th>HRA</th><th>Gross</th><th>PF</th><th>ESI</th><th>Adv.</th><th>Total Ded.</th><th>Net Pay</th></tr></thead><tbody>${tableRows}</tbody><tfoot><tr><th colspan="1">Sub-Totals:</th>${Object.values(totals).map(t => `<th>${formatCurrency(t)}</th>`).join('')}</tr></tfoot></table></div></div></div></div>`);
        });
        accordion.append(`<div class="mt-4 table-responsive"><table class="table table-bordered report-table"><tfoot class="grand-total"><tr><th colspan="1">GRAND TOTALS:</th>${Object.values(grandTotal).map(t => `<th>${formatCurrency(t)}</th>`).join('')}</tr></tfoot></table></div>`);
    }
    async function loadAvailableReports() {
        try {
            allAvailableReports = await (await fetch('/api/reports/available')).json();
            populateReportPeriodSelect();
        } catch(e) { console.error('Failed to load available reports', e); }
    }
    function populateReportPeriodSelect() {
        const filterType = $('#reportFilterType').val();
        const select = $('#reportPeriodSelect').empty();
        let options = [];
        if (filterType === 'month') {
            options = allAvailableReports.map(r => ({ value: `${r.year}_${r.month}`, text: r.text }));
        } else if (filterType === 'quarter') {
            const quarters = {};
            allAvailableReports.forEach(r => { const q = Math.floor((r.month - 1) / 3) + 1; const key = `${r.year}_Q${q}`; if(!quarters[key]) quarters[key] = { value: `${r.year}_${100+q}`, text: `Quarter ${q}, ${r.year}`}; });
            options = Object.values(quarters).sort((a,b) => b.value.localeCompare(a.value));
        } else if (filterType === 'year') {
            const years = {};
            allAvailableReports.forEach(r => { if(!years[r.year]) years[r.year] = { value: `${r.year}_0`, text: `Year ${r.year}` }; });
            options = Object.values(years).sort((a,b) => b.value.localeCompare(a.value));
        }
        
        if (options.length > 0) {
            options.forEach(o => select.append(`<option value="${o.value}">${o.text}</option>`));
            $('#loadReportBtn').prop('disabled', false);
        } else {
            select.append('<option>No reports available</option>');
            $('#loadReportBtn').prop('disabled', true);
        }
    }

    // --- Event Listeners ---
    $('#addNewEmployeeBtn').on('click', () => openEmployeeForm('add'));
    $('#employeeTable tbody').on('click', 'button.profile-btn', function() { openEmployeeProfile($(this).data('id')); });
    $('#employeeTable tbody').on('click', 'button.edit-btn', function() { openEmployeeForm('edit', $(this).data('id')); });
    $('#employeeTable tbody').on('click', 'button.delete-btn', function() { const id = $(this).data('id'), name = $(this).data('name'); $('#confirmModalBody').html(`Delete <strong>${name} (ID: ${id})</strong>?`); $('#confirmModalButton').off('click').on('click', async () => { const res = await fetch(`/api/employee/${id}`, { method: 'DELETE' }); const result = await res.json(); showAlert(result.message, res.ok ? 'success' : 'danger'); if (res.ok) { await loadEmployeeData(); await loadSalaryDataEntry(); } confirmModal.hide(); }); confirmModal.show(); });
    $('#employeeForm').on('change', '#salaryTypeSelect', function() { if ($(this).val() === 'Daily') { $('#dailyWageContainer').show(); $('#monthlyFieldsContainer').hide(); } else { $('#dailyWageContainer').hide(); $('#monthlyFieldsContainer').show(); } });
    $('#saveEmployeeForm').on('click', async function() { const form = $('#employeeForm')[0]; if (!form.checkValidity()) { form.reportValidity(); return; } const data = Object.fromEntries(new FormData(form)); data.PF_Enabled = $('[name="PF_Enabled"]').is(':checked'); data.ESI_Enabled = $('[name="ESI_Enabled"]').is(':checked'); const res = await fetch('/api/employee', { method: data.EmployeeID ? 'PUT' : 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) }); const result = await res.json(); showAlert(result.message, res.ok ? 'success' : 'danger'); if (res.ok) { employeeFormModal.hide(); await loadEmployeeData(); await loadSalaryDataEntry(); } });
    async function handleAddNewConfigItem(listType, selectId) { const newItem = prompt(`Enter new ${listType} name:`); if (newItem && newItem.trim()) { const res = await fetch(`/api/${listType}s`, { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({item: newItem}) }); const result = await res.json(); if (res.ok) { const select = $(`#${selectId}`); const currentVal = select.val(); await loadConfigList(listType, selectId, currentVal || newItem); } showAlert(result.message, res.ok ? 'success' : 'danger'); } }
    $('#addNewDesignationBtn').on('click', () => handleAddNewConfigItem('designation', 'designationSelect')); $('#addNewBankBtn').on('click', () => handleAddNewConfigItem('bank', 'bankSelect'));
    
    $('#salaryMonth, #salaryYear').on('change', loadDashboardStats);
    $('#loadMonthlyDataBtn').on('click', async () => { showAlert('Reloading data...', 'info'); await loadSalaryDataEntry(); });
    $('#salary-data-accordion').on('input', 'input[type=number]', function() { calculateRowSalary($(this).closest('tr')); });
    $('#salary-data-accordion').on('change', '.group-select-checkbox', function() { $(this).closest('.accordion-item').find('tbody .row-select-checkbox').prop('checked', $(this).prop('checked')); });
    $('#applyToSelectedBtn').on('click', function() { const fieldMap = {'work_days': '.work-days', 'ot_hours': '.ot-hours', 'bonus': '.bonus', 'advance': '.advance'}; const field = $('#applyFieldSelect').val(); const value = $('#applyValueInput').val(); if (value === '' || isNaN(value)) { showAlert('Please enter a valid number.', 'warning'); return; } const checkedRows = $('#salary-data-accordion .row-select-checkbox:checked'); if(checkedRows.length === 0) { showAlert('No employees selected.', 'warning'); return; } checkedRows.each(function() { $(this).closest('tr').find(fieldMap[field]).val(value).trigger('input'); }); });
    $('#saveMonthlyDataBtn').on('click', async function() { const employeeData = []; $('#salary-data-accordion tbody tr[data-id]').each(function() { const tr = $(this); employeeData.push({ EmployeeID: tr.data('id').toString(), WorkingDays: tr.find('.work-days').val(), OT_Hours: tr.find('.ot-hours').val(), Bonus: tr.find('.bonus').val(), Advance: tr.find('.advance').val() }); }); if (employeeData.length === 0) { return; } const res = await fetch('/api/monthly_data', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({year:$('#salaryYear').val(),month:$('#salaryMonth').val(),employeeData})}); const result = await res.json(); showAlert(result.message, res.ok ? 'success' : 'danger'); });

    $('#generateReportBtn').on('click', async function() {
        const btn = $(this); btn.prop('disabled', true).find('i').removeClass('bi-calculator').addClass('spinner-border spinner-border-sm');
        try {
            const payload = {year: $('#salaryYear').val(), month: $('#salaryMonth').val(), totalDaysInMonth: $('#totalDaysInMonth').val()};
            const response = await fetch('/api/generate_salary', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload)});
            const result = await response.json(); if (!response.ok) throw new Error(result.message);
            await Promise.all([loadDashboardStats(), loadAvailableReports(), renderDashboardChart()]);
            showAlert(result.message, 'success');
            // Automatically switch to reports tab and load the generated report
            new bootstrap.Tab(document.querySelector('#reports-tab')).show();
            $('#reportFilterType').val('month'); // Set filter to monthly
            populateReportPeriodSelect(); // Repopulate to show the new report
            $('#reportPeriodSelect').val(`${payload.year}_${payload.month}`); // Select it
            $('#loadReportBtn').click(); // And load it
        } catch (e) { showAlert(e.message, 'danger');
        } finally { btn.prop('disabled', false).find('i').removeClass('spinner-border spinner-border-sm').addClass('bi-calculator'); }
    });

    $('#reportFilterType').on('change', populateReportPeriodSelect);

    $('#loadReportBtn').on('click', async function() {
        const selected = $('#reportPeriodSelect').val();
        if (!selected) { showAlert('Please select a report period.', 'warning'); return; }
        const periodText = $('#reportPeriodSelect option:selected').text();
        const [year, month] = selected.split('_');
        const btn = $(this); btn.prop('disabled', true).html('<span class="spinner-border spinner-border-sm"></span>');
        try {
            const response = await fetch(`/api/report/${year}/${month}`);
            const result = await response.json(); if (!response.ok) throw new Error(result.message);
            renderReport(result.results, periodText);
            $('#reportDownloadActions').show();
            $('#downloadDetailedExcelBtn').attr('href', `/export/report/excel/${year}/${month}`);
            $('#downloadBankFileBtn').attr('href', `/export/bank_report/excel/${year}/${month}`);
            showAlert(`Report for ${periodText} loaded.`, 'success');
        } catch(e) { showAlert(`Error loading report: ${e.message}`, 'danger');
        } finally { btn.prop('disabled', false).text('Load Report'); }
    });
    
    $('#processImportBtn').on('click', async function() {
        const form = $('#bulkImportForm')[0];
        const fileInput = $('#employeeFile')[0];
        if (fileInput.files.length === 0) { showAlert('Please select a file to import.', 'warning'); return; }
        const btn = $(this); btn.prop('disabled', true).find('.spinner-border').removeClass('d-none');
        const formData = new FormData(form);
        try {
            const response = await fetch('/api/import/employees', { method: 'POST', body: formData });
            const result = await response.json();
            showAlert(result.message, response.ok ? 'success' : 'danger');
            if (response.ok) { bulkImportModal.hide(); await loadEmployeeData(); await loadSalaryDataEntry(); }
        } catch (e) { showAlert('An unexpected error occurred during import.', 'danger');
        } finally { btn.prop('disabled', false).find('.spinner-border').addClass('d-none'); form.reset();}
    });
    $('#saveSettingsBtn').on('click', async function() { const data = { name: $('#setting_name').val(), address_line1: $('#setting_address_line1').val(), address_line2: $('#setting_address_line2').val(), pf_rate: $('#setting_pf_rate').val(), esi_employee_rate: $('#setting_esi_employee_rate').val(), esi_gross_cap: $('#setting_esi_gross_cap').val(), new_password: $('#setting_new_password').val() }; const res = await fetch('/api/settings', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(data)}); const result = await res.json(); showAlert(result.message, res.ok ? 'success' : 'danger'); if(res.ok) { $('#setting_new_password').val(''); await loadSettings(); settingsModal.hide(); } });

    // --- Initial Page Load ---
    (async () => {
        if ($('#main-tabs').length) {
            initializeMonthYearSelectors();
            await Promise.all([
                loadSettings(),
                loadEmployeeData(),
                loadAvailableReports(),
                renderDashboardChart()
            ]);
            // Load these sequentially after the first batch
            await loadDashboardStats();
            await loadSalaryDataEntry();
        }
    })();
});