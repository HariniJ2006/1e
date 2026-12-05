import os
import csv
import datetime
import urllib.request
import urllib.parse
import base64
import json

# File paths
VEHICLES_FILE = "vehicles.csv"
HISTORY_FILE = "history.csv"
REPORTS_DIR = "reports"

# Ensure reports directory exists
if not os.path.exists(REPORTS_DIR):
    os.makedirs(REPORTS_DIR)


# =====================================================================
# DATA PERSISTENCE FUNCTIONS
# =====================================================================

def load_vehicles():
    """Loads vehicles from CSV file. Returns a list of dictionaries."""
    vehicles = []
    if not os.path.exists(VEHICLES_FILE):
        return vehicles
    try:
        with open(VEHICLES_FILE, mode="r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                vehicles.append(row)
    except Exception as e:
        print(f"[Error] Failed to read vehicles database: {e}")
    return vehicles


def save_vehicles(vehicles):
    """Saves vehicles list of dictionaries to CSV file."""
    headers = ["VehicleNumber", "OwnerName", "VehicleType", "PhoneNumber", "LastServiceDate", "NextServiceDate"]
    try:
        with open(VEHICLES_FILE, mode="w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=headers)
            writer.writeheader()
            for v in vehicles:
                writer.writerow(v)
    except Exception as e:
        print(f"[Error] Failed to save vehicles database: {e}")


def load_history():
    """Loads service history from CSV file. Returns a list of dictionaries."""
    history = []
    if not os.path.exists(HISTORY_FILE):
        return history
    try:
        with open(HISTORY_FILE, mode="r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                history.append(row)
    except Exception as e:
        print(f"[Error] Failed to read service history: {e}")
    return history


def save_history(history_records):
    """Saves service history list of dictionaries to CSV file."""
    headers = ["VehicleNumber", "ServiceDate"]
    try:
        with open(HISTORY_FILE, mode="w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=headers)
            writer.writeheader()
            for r in history_records:
                writer.writerow(r)
    except Exception as e:
        print(f"[Error] Failed to save service history: {e}")


# =====================================================================
# UTILITIES & CALCULATIONS
# =====================================================================

def calculate_next_service(last_service_date_str):
    """Adds 90 days to the last service date string (YYYY-MM-DD)."""
    try:
        last_date = datetime.datetime.strptime(last_service_date_str, "%Y-%m-%d").date()
        next_date = last_date + datetime.timedelta(days=90)
        return next_date.strftime("%Y-%m-%d")
    except ValueError:
        return "N/A"


def get_remaining_days_and_status(next_service_date_str):
    """Calculates remaining days relative to today and returns (days, status)."""
    if next_service_date_str == "N/A":
        return 0, "Unknown"
    
    try:
        next_date = datetime.datetime.strptime(next_service_date_str, "%Y-%m-%d").date()
        today = datetime.date.today()
        remaining_days = (next_date - today).days
        
        if remaining_days > 0:
            status = f"Due in {remaining_days} days"
        elif remaining_days == 0:
            status = "Due Today"
        else:
            status = "Overdue"
            
        return remaining_days, status
    except ValueError:
        return 0, "Unknown"


def count_services(vehicle_number, history_records):
    """Counts how many times a vehicle has been serviced using the history data."""
    count = 0
    for record in history_records:
        if record["VehicleNumber"].strip().upper() == vehicle_number.strip().upper():
            count += 1
    return count


# =====================================================================
# TWILIO SMS SERVICE
# =====================================================================

def send_sms(to_number, body):
    """Sends SMS using Twilio API via Python's standard library urllib."""
    account_sid = os.environ.get("TWILIO_ACCOUNT_SID")
    auth_token = os.environ.get("TWILIO_AUTH_TOKEN")
    from_number = os.environ.get("TWILIO_FROM_NUMBER")
    
    if not all([account_sid, auth_token, from_number]):
        print("\n[Warning] Twilio credentials not configured in environment variables.")
        print("Please set TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, and TWILIO_FROM_NUMBER.")
        return False
        
    url = f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json"
    
    # URL encode POST parameters
    data = urllib.parse.urlencode({
        "To": to_number,
        "From": from_number,
        "Body": body
    }).encode("utf-8")
    
    # Setup request with basic auth
    req = urllib.request.Request(url, data=data, method="POST")
    auth_str = f"{account_sid}:{auth_token}"
    auth_b64 = base64.b64encode(auth_str.encode("utf-8")).decode("utf-8")
    req.add_header("Authorization", f"Basic {auth_b64}")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    
    try:
        print(f"Connecting to Twilio for {to_number}...")
        with urllib.request.urlopen(req, timeout=10) as response:
            res_data = response.read().decode("utf-8")
            res_json = json.loads(res_data)
            if response.status == 201:
                print(f"[Success] SMS reminder sent successfully! SMS SID: {res_json.get('sid')}")
                return True
            else:
                print(f"[Error] Twilio returned status code {response.status}: {res_json}")
                return False
    except urllib.error.HTTPError as he:
        try:
            err_details = json.loads(he.read().decode("utf-8"))
            print(f"[Twilio API Error] Code {err_details.get('code')}: {err_details.get('message')}")
        except Exception:
            print(f"[HTTP Error] {he.code}: {he.reason}")
        return False
    except Exception as e:
        print(f"[Error] Failed to connect/send SMS: {e}")
        return False


# =====================================================================
# PDF REPORT GENERATOR (REPORTLAB)
# =====================================================================

def generate_pdf_report(vehicle, history_records):
    """Builds a professional PDF service report for the vehicle using ReportLab."""
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib import colors
    except ImportError:
        print("\n[Error] The 'reportlab' library is required to generate PDF reports.")
        print("Please install it using: pip install reportlab")
        return False

    v_num = vehicle["VehicleNumber"]
    pdf_filename = os.path.join(REPORTS_DIR, f"report_{v_num}.pdf")
    
    # Calculate status and counters
    remaining_days, status = get_remaining_days_and_status(vehicle["NextServiceDate"])
    total_services = count_services(v_num, history_records)
    
    # Create the document
    doc = SimpleDocTemplate(
        pdf_filename,
        pagesize=letter,
        rightMargin=40, leftMargin=40, topMargin=40, bottomMargin=40
    )
    
    styles = getSampleStyleSheet()
    
    # Custom Styles
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=24,
        textColor=colors.HexColor("#1A365D"),
        spaceAfter=15,
        alignment=1 # Center
    )
    
    section_heading = ParagraphStyle(
        'SectionHeading',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=14,
        textColor=colors.HexColor("#2B6CB0"),
        spaceBefore=15,
        spaceAfter=8
    )
    
    cell_label = ParagraphStyle(
        'CellLabel',
        fontName='Helvetica-Bold',
        fontSize=10,
        textColor=colors.HexColor("#2D3748")
    )
    
    cell_val = ParagraphStyle(
        'CellVal',
        fontName='Helvetica',
        fontSize=10,
        textColor=colors.HexColor("#4A5568")
    )
    
    table_hdr = ParagraphStyle(
        'TableHdr',
        fontName='Helvetica-Bold',
        fontSize=10,
        textColor=colors.white
    )
    
    story = []
    
    # 1. Header
    story.append(Paragraph("VEHICLE SERVICE REPORT", title_style))
    story.append(Paragraph(f"Generated on: {datetime.date.today().strftime('%B %d, %Y')}", cell_val))
    story.append(Spacer(1, 15))
    
    # 2. Vehicle Details Section
    story.append(Paragraph("Vehicle Specifications", section_heading))
    
    # Status color formatting in PDF
    status_color = "#38A169" # Green default
    if "Overdue" in status:
        status_color = "#E53E3E" # Red
    elif "Today" in status:
        status_color = "#DD6B20" # Orange
        
    details_data = [
        [Paragraph("Vehicle Number", cell_label), Paragraph(v_num, cell_val), 
         Paragraph("Owner Name", cell_label), Paragraph(vehicle["OwnerName"], cell_val)],
        [Paragraph("Vehicle Type", cell_label), Paragraph(vehicle["VehicleType"], cell_val), 
         Paragraph("Phone Number", cell_label), Paragraph(vehicle["PhoneNumber"], cell_val)],
        [Paragraph("Last Service Date", cell_label), Paragraph(vehicle["LastServiceDate"], cell_val), 
         Paragraph("Next Service Date", cell_label), Paragraph(vehicle["NextServiceDate"], cell_val)],
        [Paragraph("Service Status", cell_label), Paragraph(f"<font color='{status_color}'><b>{status}</b></font>", cell_val), 
         Paragraph("Total Services", cell_label), Paragraph(str(total_services), cell_val)]
    ]
    
    details_table = Table(details_data, colWidths=[120, 140, 120, 140])
    details_table.setStyle(TableStyle([
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E0")),
        ('BACKGROUND', (0,0), (0,-1), colors.HexColor("#EDF2F7")),
        ('BACKGROUND', (2,0), (2,-1), colors.HexColor("#EDF2F7")),
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
    ]))
    
    story.append(details_table)
    story.append(Spacer(1, 20))
    
    # 3. History Section
    story.append(Paragraph("Complete Service History", section_heading))
    
    # Filter history
    v_history = [r for r in history_records if r["VehicleNumber"].strip().upper() == v_num.strip().upper()]
    # Sort history descending
    v_history.sort(key=lambda x: x["ServiceDate"], reverse=True)
    
    if len(v_history) == 0:
        story.append(Paragraph("No completed services recorded for this vehicle.", cell_val))
    else:
        history_data = [[Paragraph("No.", table_hdr), Paragraph("Service Date", table_hdr), Paragraph("Service Event Summary", table_hdr)]]
        for idx, record in enumerate(v_history, 1):
            history_data.append([
                Paragraph(str(idx), cell_val),
                Paragraph(record["ServiceDate"], cell_val),
                Paragraph(f"Routine Service #{idx}", cell_val)
            ])
            
        history_table = Table(history_data, colWidths=[50, 150, 320])
        history_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#2B6CB0")),
            ('ALIGN', (0,0), (-1,-1), 'LEFT'),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#E2E8F0")),
            ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F7FAFC")]),
            ('TOPPADDING', (0,0), (-1,-1), 6),
            ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ]))
        story.append(history_table)
        
    try:
        doc.build(story)
        print(f"\n[Success] Report generated: {pdf_filename}")
        return True
    except Exception as e:
        print(f"[Error] Failed to build PDF document: {e}")
        return False


# =====================================================================
# MENU CONTROLLERS
# =====================================================================

def prompt_non_empty(label):
    """Helper to prompt for and validate a non-empty string."""
    while True:
        value = input(f"Enter {label}: ").strip()
        if value:
            return value
        print(f"[Validation Error] {label} cannot be empty. Please try again.")


def prompt_date(label, min_date_str=None):
    """Helper to prompt for and validate a YYYY-MM-DD date."""
    while True:
        value = input(f"Enter {label} (YYYY-MM-DD): ").strip()
        try:
            d = datetime.datetime.strptime(value, "%Y-%m-%d").date()
            if min_date_str:
                min_d = datetime.datetime.strptime(min_date_str, "%Y-%m-%d").date()
                if d < min_d:
                    print(f"[Validation Error] Date cannot be before last service date ({min_date_str}).")
                    continue
            return value
        except ValueError:
            print("[Validation Error] Invalid date format. Must be YYYY-MM-DD. Please try again.")


def prompt_phone(label):
    """Helper to prompt for and validate a phone number."""
    while True:
        value = input(f"Enter {label}: ").strip()
        # Clean spacing, dashes, and ensure digits exist
        clean = "".join([c for c in value if c.isdigit() or c in "+-"])
        if clean and len([c for c in clean if c.isdigit()]) >= 7:
            return clean
        print("[Validation Error] Invalid phone number. Must contain at least 7 digits.")


def menu_register_vehicle():
    """Allows registering a new vehicle with duplicate checks and validation."""
    print("\n--- 1. REGISTER NEW VEHICLE ---")
    vehicles = load_vehicles()
    
    # Prompt and validate unique Vehicle Number
    while True:
        v_num = prompt_non_empty("Vehicle Number").upper()
        # Check for duplicates
        duplicate = False
        for v in vehicles:
            if v["VehicleNumber"].strip().upper() == v_num:
                duplicate = True
                break
        if not duplicate:
            break
        print(f"[Duplicate Error] Vehicle '{v_num}' is already registered. Try another number.")
        
    owner_name = prompt_non_empty("Owner Name")
    v_type = prompt_non_empty("Vehicle Type")
    phone = prompt_phone("Phone Number")
    last_service = prompt_date("Last Service Date")
    
    # Calculate next service date (+90 days)
    next_service = calculate_next_service(last_service)
    
    new_vehicle = {
        "VehicleNumber": v_num,
        "OwnerName": owner_name,
        "VehicleType": v_type,
        "PhoneNumber": phone,
        "LastServiceDate": last_service,
        "NextServiceDate": next_service
    }
    
    vehicles.append(new_vehicle)
    save_vehicles(vehicles)
    
    print(f"\n[Success] Vehicle {v_num} registered successfully!")
    print(f"Next Service calculated for: {next_service}")


def menu_update_service():
    """Logs a new service completion, updates Last Service and history log."""
    print("\n--- 2. UPDATE VEHICLE SERVICE ---")
    vehicles = load_vehicles()
    if not vehicles:
        print("[Info] No vehicles registered yet. Please register a vehicle first.")
        return
        
    v_num = prompt_non_empty("Vehicle Number").upper()
    
    # Locate vehicle
    vehicle_idx = -1
    for i, v in enumerate(vehicles):
        if v["VehicleNumber"].strip().upper() == v_num:
            vehicle_idx = i
            break
            
    if vehicle_idx == -1:
        print(f"[Error] Vehicle '{v_num}' is not registered in the system.")
        return
        
    vehicle = vehicles[vehicle_idx]
    print(f"Vehicle Found: {vehicle['OwnerName']}'s {vehicle['VehicleType']} (Last serviced: {vehicle['LastServiceDate']})")
    
    # Prompt for new service date (must not be earlier than existing last service date)
    new_service_date = prompt_date("New Service Date", min_date_str=vehicle["LastServiceDate"])
    
    # Update vehicle's records
    vehicle["LastServiceDate"] = new_service_date
    vehicle["NextServiceDate"] = calculate_next_service(new_service_date)
    vehicles[vehicle_idx] = vehicle
    save_vehicles(vehicles)
    
    # Append to history
    history = load_history()
    history.append({
        "VehicleNumber": v_num,
        "ServiceDate": new_service_date
    })
    save_history(history)
    
    print(f"\n[Success] Service logged! Last service date updated to {new_service_date}.")
    print(f"Next service is due on: {vehicle['NextServiceDate']}")


def menu_search_vehicle():
    """Searches for a vehicle and displays specifications, reminders, and counts."""
    print("\n--- 3. SEARCH VEHICLE ---")
    vehicles = load_vehicles()
    if not vehicles:
        print("[Info] No vehicles registered yet.")
        return
        
    v_num = prompt_non_empty("Vehicle Number").upper()
    
    found_vehicle = None
    for v in vehicles:
        if v["VehicleNumber"].strip().upper() == v_num:
            found_vehicle = v
            break
            
    if not found_vehicle:
        print(f"[Error] Vehicle '{v_num}' not found.")
        return
        
    history = load_history()
    total_services = count_services(v_num, history)
    remaining_days, status = get_remaining_days_and_status(found_vehicle["NextServiceDate"])
    
    # Format and print
    print("\n========================================")
    print(f" VEHICLE DETAILS: {v_num}")
    print("========================================")
    print(f" Owner Name:        {found_vehicle['OwnerName']}")
    print(f" Vehicle Type:      {found_vehicle['VehicleType']}")
    print(f" Phone Number:      {found_vehicle['PhoneNumber']}")
    print(f" Last Service Date: {found_vehicle['LastServiceDate']}")
    print(f" Next Service Date: {found_vehicle['NextServiceDate']}")
    print(f" Remaining Days:    {remaining_days} days")
    print(f" Service Status:    {status}")
    print(f" Total Services:    {total_services} logged")
    print("========================================")


def menu_view_service_history():
    """Lists history dates of a specific vehicle."""
    print("\n--- 4. VIEW SERVICE HISTORY ---")
    v_num = prompt_non_empty("Vehicle Number").upper()
    
    # Verify vehicle exists
    vehicles = load_vehicles()
    vehicle_exists = any(v["VehicleNumber"].strip().upper() == v_num for v in vehicles)
    if not vehicle_exists:
        print(f"[Warning] Vehicle '{v_num}' is not registered in the system.")
        
    history = load_history()
    v_history = [r for r in history if r["VehicleNumber"].strip().upper() == v_num]
    
    print(f"\nService history logs for '{v_num}':")
    if not v_history:
        print(" -> No service records found.")
    else:
        # Sort by date descending
        v_history.sort(key=lambda x: x["ServiceDate"], reverse=True)
        for idx, h in enumerate(v_history, 1):
            print(f" {idx}. Service Date: {h['ServiceDate']}")


def menu_send_sms_reminder():
    """Identifies due/overdue vehicles within 7 days and triggers SMS alerts."""
    print("\n--- 5. SEND SMS REMINDER ---")
    vehicles = load_vehicles()
    if not vehicles:
        print("[Info] No vehicles registered yet.")
        return
        
    due_vehicles = []
    for v in vehicles:
        rem_days, status = get_remaining_days_and_status(v["NextServiceDate"])
        # Next service date within 7 days or overdue (remaining_days <= 7)
        if rem_days <= 7:
            due_vehicles.append((v, rem_days, status))
            
    if not due_vehicles:
        print("[Info] No vehicles are due or overdue within the next 7 days.")
        return
        
    print(f"Found {len(due_vehicles)} vehicle(s) requiring attention:")
    for idx, (v, rem_days, status) in enumerate(due_vehicles, 1):
        print(f" {idx}. {v['VehicleNumber']} ({v['OwnerName']}) - Status: {status} (Next service: {v['NextServiceDate']})")
        
    confirm = input("\nSend SMS reminders to all matching owners? (y/n): ").strip().lower()
    if confirm != 'y':
        print("[Info] SMS sending cancelled.")
        return
        
    success_count = 0
    for v, rem_days, status in due_vehicles:
        # Construct message body
        msg_body = f"Hi {v['OwnerName']}, your vehicle {v['VehicleNumber']} is due for service on {v['NextServiceDate']}. Status: {status}. Please schedule a service soon!"
        # Call send_sms
        if send_sms(v["PhoneNumber"], msg_body):
            success_count += 1
            
    print(f"\n[Info] Process completed. Sent {success_count} / {len(due_vehicles)} SMS successfully.")


def menu_generate_pdf_report():
    """Triggers PDF generation for a specific vehicle."""
    print("\n--- 6. GENERATE PDF REPORT ---")
    vehicles = load_vehicles()
    if not vehicles:
        print("[Info] No vehicles registered yet.")
        return
        
    v_num = prompt_non_empty("Vehicle Number").upper()
    
    found_vehicle = None
    for v in vehicles:
        if v["VehicleNumber"].strip().upper() == v_num:
            found_vehicle = v
            break
            
    if not found_vehicle:
        print(f"[Error] Vehicle '{v_num}' not found.")
        return
        
    history = load_history()
    generate_pdf_report(found_vehicle, history)


# =====================================================================
# MAIN MENU LOOP
# =====================================================================

def display_menu():
    print("\n========================================")
    print("   VEHICLE SERVICE REMINDER SYSTEM")
    print("========================================")
    print(" 1. Register Vehicle")
    print(" 2. Update Service")
    print(" 3. Search Vehicle")
    print(" 4. View Service History")
    print(" 5. Send SMS Reminder")
    print(" 6. Generate PDF Report")
    print(" 7. Exit")
    print("========================================")


def main():
    while True:
        display_menu()
        try:
            choice_input = input("Enter your choice (1-7): ").strip()
            if not choice_input:
                continue
                
            choice = int(choice_input)
            
            if choice == 1:
                menu_register_vehicle()
            elif choice == 2:
                menu_update_service()
            elif choice == 3:
                menu_search_vehicle()
            elif choice == 4:
                menu_view_service_history()
            elif choice == 5:
                menu_send_sms_reminder()
            elif choice == 6:
                menu_generate_pdf_report()
            elif choice == 7:
                print("\nThank you for using Vehicle Service Reminder System. Goodbye!")
                break
            else:
                print("[Error] Choice out of range. Please select an option between 1 and 7.")
                
        except ValueError:
            print("[Error] Invalid input. Please enter a valid number (1-7).")
        except Exception as e:
            print(f"[Critical Error] An unexpected error occurred: {e}")
            print("Please try again.")


if __name__ == "__main__":
    # If run in console, run the main CLI loop
    main()
