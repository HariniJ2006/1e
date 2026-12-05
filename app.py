"""
Vehicle Service Reminder System - Flask Backend with SQLite
===========================================================
REST API backend that connects to the existing 3D frontend.
Database (vehicles.db) is created automatically on startup.

Tables:
  - vehicles        : Vehicle registration records
  - service_history : Service event log records

Endpoints:
  GET  /api/vehicles                       -> List all vehicles with computed status
  POST /api/vehicles                       -> Register a new vehicle
  POST /api/service                        -> Log a completed service
  GET  /api/vehicles/<num>/history         -> Get history for one vehicle
  POST /api/vehicles/<num>/sms            -> Send SMS via Twilio
  POST /api/vehicles/<num>/report         -> Generate PDF report
  GET  /reports/<filename>                -> Download a generated PDF
  GET  /                                  -> Serve the frontend (index.html)
"""

import os
import sqlite3
import datetime
from contextlib import contextmanager
from flask import Flask, jsonify, request, send_from_directory, abort

# ─── Configuration ────────────────────────────────────────────────────────────

BASE_DIR    = os.path.dirname(os.path.abspath(__file__))
DB_PATH     = os.path.join(BASE_DIR, "vehicles.db")
REPORTS_DIR = os.path.join(BASE_DIR, "reports")

# Twilio credentials (set these as environment variables or edit below)
TWILIO_ACCOUNT_SID = os.environ.get("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN  = os.environ.get("TWILIO_AUTH_TOKEN", "")
TWILIO_FROM_NUMBER = os.environ.get("TWILIO_FROM_NUMBER", "")   # e.g. "+15005550006"

# ─── Flask App ────────────────────────────────────────────────────────────────

app = Flask(__name__, static_folder=".", static_url_path="")

# ─── Database Setup ───────────────────────────────────────────────────────────

def init_db():
    """
    Create the SQLite database and tables if they do not already exist.
    Called once when the application starts.
    """
    os.makedirs(REPORTS_DIR, exist_ok=True)

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()

        # Vehicles table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS vehicles (
                VehicleNumber  TEXT PRIMARY KEY,
                OwnerName      TEXT NOT NULL,
                VehicleType    TEXT NOT NULL,
                PhoneNumber    TEXT NOT NULL,
                LastServiceDate TEXT NOT NULL,
                NextServiceDate TEXT NOT NULL
            )
        """)

        # Service history table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS service_history (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                VehicleNumber  TEXT NOT NULL,
                ServiceDate    TEXT NOT NULL,
                FOREIGN KEY (VehicleNumber) REFERENCES vehicles (VehicleNumber)
            )
        """)

        conn.commit()
    print(f"[DB] Database initialised at: {DB_PATH}")


@contextmanager
def get_db():
    """Context manager that provides a SQLite connection with row_factory set."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row          # Allows dict-like column access
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

# ─── Business Logic Helpers ───────────────────────────────────────────────────

def calculate_next_service(last_service_date_str: str) -> str:
    """Return the next service date as YYYY-MM-DD (90 days after last service)."""
    last_date = datetime.datetime.strptime(last_service_date_str, "%Y-%m-%d").date()
    next_date = last_date + datetime.timedelta(days=90)
    return next_date.strftime("%Y-%m-%d")


def get_remaining_days_and_status(next_service_date_str: str):
    """
    Calculate days remaining until next service and return a status string.
    Status values:
      - "Due in X days"  (positive days remaining)
      - "Due Today"      (0 days remaining)
      - "Overdue"        (negative days remaining)
    """
    next_date = datetime.datetime.strptime(next_service_date_str, "%Y-%m-%d").date()
    today     = datetime.date.today()
    diff      = (next_date - today).days

    if diff > 0:
        status = f"Due in {diff} days"
    elif diff == 0:
        status = "Due Today"
    else:
        status = "Overdue"

    return diff, status


def format_vehicle(row, total_services: int) -> dict:
    """Serialize a vehicle DB row into the JSON format expected by the frontend."""
    next_service_date = row["NextServiceDate"]
    rem_days, status  = get_remaining_days_and_status(next_service_date)

    return {
        "VehicleNumber":   row["VehicleNumber"],
        "OwnerName":       row["OwnerName"],
        "VehicleType":     row["VehicleType"],
        "PhoneNumber":     row["PhoneNumber"],
        "LastServiceDate": row["LastServiceDate"],
        "NextServiceDate": next_service_date,
        "RemainingDays":   rem_days,
        "Status":          status,
        "TotalServices":   total_services
    }


def send_sms(to_number: str, body: str) -> bool:
    """
    Send an SMS via the Twilio REST API using only Python stdlib (urllib).
    Returns True on success, False on failure.
    """
    if not all([TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_FROM_NUMBER]):
        print("[SMS] Twilio credentials not configured. Skipping real SMS.")
        return False

    import urllib.request
    import urllib.parse
    import base64

    url  = f"https://api.twilio.com/2010-04-01/Accounts/{TWILIO_ACCOUNT_SID}/Messages.json"
    data = urllib.parse.urlencode({
        "From": TWILIO_FROM_NUMBER,
        "To":   to_number,
        "Body": body
    }).encode("utf-8")

    credentials = base64.b64encode(
        f"{TWILIO_ACCOUNT_SID}:{TWILIO_AUTH_TOKEN}".encode()
    ).decode("ascii")

    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Authorization", f"Basic {credentials}")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")

    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            print(f"[SMS] Sent successfully. Status: {resp.status}")
            return True
    except Exception as e:
        print(f"[SMS] Error sending SMS: {e}")
        return False


def generate_pdf_report(vehicle: dict, history: list) -> bool:
    """
    Generate a PDF report using ReportLab and save it to the reports/ directory.
    Returns True on success, False if ReportLab is not installed or an error occurs.
    """
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib import colors
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import inch
        from reportlab.platypus import (
            SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
        )
    except ImportError:
        print("[PDF] ReportLab is not installed. Run: pip install reportlab")
        return False

    try:
        os.makedirs(REPORTS_DIR, exist_ok=True)
        v_num    = vehicle["VehicleNumber"]
        filename = f"report_{v_num}.pdf"
        filepath = os.path.join(REPORTS_DIR, filename)

        doc    = SimpleDocTemplate(filepath, pagesize=A4,
                                   rightMargin=50, leftMargin=50,
                                   topMargin=60, bottomMargin=60)
        styles = getSampleStyleSheet()
        story  = []

        # ── Title ────────────────────────────────────────────────────────────
        title_style = ParagraphStyle(
            "TitleStyle",
            parent=styles["Heading1"],
            fontSize=22,
            textColor=colors.HexColor("#1A365D"),
            spaceAfter=6
        )
        story.append(Paragraph("Vehicle Service Report", title_style))
        story.append(Paragraph(
            f"Generated: {datetime.date.today().strftime('%B %d, %Y')}",
            styles["Normal"]
        ))
        story.append(HRFlowable(width="100%", thickness=2,
                                color=colors.HexColor("#2B6CB0")))
        story.append(Spacer(1, 0.2 * inch))

        # ── Vehicle Details Table ─────────────────────────────────────────────
        _, status = get_remaining_days_and_status(vehicle["NextServiceDate"])
        details_data = [
            ["Vehicle Number",   v_num],
            ["Owner Name",       vehicle["OwnerName"]],
            ["Vehicle Type",     vehicle["VehicleType"]],
            ["Phone Number",     vehicle["PhoneNumber"]],
            ["Last Service Date", vehicle["LastServiceDate"]],
            ["Next Service Date", vehicle["NextServiceDate"]],
            ["Service Status",   status],
            ["Total Services",   str(vehicle.get("TotalServices", len(history)))],
        ]

        table = Table(details_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EBF4FF")),
            ("TEXTCOLOR",  (0, 0), (0, -1), colors.HexColor("#1A365D")),
            ("FONTNAME",   (0, 0), (0, -1), "Helvetica-Bold"),
            ("FONTSIZE",   (0, 0), (-1, -1), 10),
            ("ROWBACKGROUNDS", (0, 0), (-1, -1),
             [colors.white, colors.HexColor("#F7FAFC")]),
            ("GRID",       (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E0")),
            ("VALIGN",     (0, 0), (-1, -1), "MIDDLE"),
            ("PADDING",    (0, 0), (-1, -1), 8),
        ]))
        story.append(table)
        story.append(Spacer(1, 0.3 * inch))

        # ── Service History Table ─────────────────────────────────────────────
        story.append(Paragraph("Complete Service History", styles["Heading2"]))
        story.append(Spacer(1, 0.1 * inch))

        v_history = sorted(
            [h for h in history if h["VehicleNumber"].upper() == v_num.upper()],
            key=lambda x: x["ServiceDate"],
            reverse=True
        )

        if v_history:
            hist_data = [["#", "Service Date", "Description"]]
            for idx, h in enumerate(v_history, start=1):
                hist_data.append([str(idx), h["ServiceDate"], "Routine Service Maintenance Completed"])

            hist_table = Table(hist_data, colWidths=[0.4 * inch, 2 * inch, 4.1 * inch])
            hist_table.setStyle(TableStyle([
                ("BACKGROUND",  (0, 0), (-1, 0), colors.HexColor("#2B6CB0")),
                ("TEXTCOLOR",   (0, 0), (-1, 0), colors.white),
                ("FONTNAME",    (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE",    (0, 0), (-1, -1), 9),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1),
                 [colors.white, colors.HexColor("#F7FAFC")]),
                ("GRID",        (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E0")),
                ("VALIGN",      (0, 0), (-1, -1), "MIDDLE"),
                ("PADDING",     (0, 0), (-1, -1), 7),
            ]))
            story.append(hist_table)
        else:
            story.append(Paragraph("No service history recorded for this vehicle.",
                                   styles["Normal"]))

        story.append(Spacer(1, 0.4 * inch))
        story.append(HRFlowable(width="100%", thickness=1,
                                color=colors.HexColor("#CBD5E0")))
        story.append(Spacer(1, 0.1 * inch))
        footer_style = ParagraphStyle(
            "Footer",
            parent=styles["Normal"],
            fontSize=8,
            textColor=colors.HexColor("#A0AEC0"),
            alignment=1   # centre
        )
        story.append(Paragraph(
            "AutoKeep Vehicle Service Reminder System &bull; Generated Automatically",
            footer_style
        ))

        doc.build(story)
        print(f"[PDF] Report saved: {filepath}")
        return True

    except Exception as e:
        print(f"[PDF] Error generating report: {e}")
        return False

# ─── Routes ───────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    """Serve the frontend index.html from the project root."""
    return app.send_static_file("index.html")


@app.route("/api/vehicles", methods=["GET"])
def get_vehicles():
    """Return all registered vehicles with computed next-service status."""
    try:
        with get_db() as conn:
            rows = conn.execute("SELECT * FROM vehicles").fetchall()
            result = []
            for row in rows:
                count = conn.execute(
                    "SELECT COUNT(*) FROM service_history WHERE VehicleNumber = ?",
                    (row["VehicleNumber"],)
                ).fetchone()[0]
                result.append(format_vehicle(row, count))
        return jsonify(result), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/vehicles", methods=["POST"])
def register_vehicle():
    """Register a new vehicle. Prevents duplicate vehicle numbers."""
    try:
        data         = request.get_json() or {}
        v_num        = data.get("VehicleNumber", "").strip().upper()
        owner_name   = data.get("OwnerName", "").strip()
        v_type       = data.get("VehicleType", "").strip()
        phone        = data.get("PhoneNumber", "").strip()
        last_service = data.get("LastServiceDate", "").strip()

        # Required-field validation
        if not all([v_num, owner_name, v_type, phone, last_service]):
            return jsonify({"error": "All fields are required."}), 400

        # Date format validation
        try:
            datetime.datetime.strptime(last_service, "%Y-%m-%d")
        except ValueError:
            return jsonify({"error": "Invalid date format. Use YYYY-MM-DD."}), 400

        next_service = calculate_next_service(last_service)

        with get_db() as conn:
            # Duplicate check
            existing = conn.execute(
                "SELECT VehicleNumber FROM vehicles WHERE VehicleNumber = ?",
                (v_num,)
            ).fetchone()
            if existing:
                return jsonify({"error": f"Vehicle '{v_num}' is already registered."}), 409

            conn.execute(
                """INSERT INTO vehicles
                   (VehicleNumber, OwnerName, VehicleType, PhoneNumber,
                    LastServiceDate, NextServiceDate)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (v_num, owner_name, v_type, phone, last_service, next_service)
            )
            row = conn.execute(
                "SELECT * FROM vehicles WHERE VehicleNumber = ?", (v_num,)
            ).fetchone()

        return jsonify(format_vehicle(row, 0)), 201

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/service", methods=["POST"])
def update_service():
    """
    Log a completed service for a vehicle.
    Updates LastServiceDate / NextServiceDate in vehicles table,
    and inserts a record in service_history.
    """
    try:
        data             = request.get_json() or {}
        v_num            = data.get("VehicleNumber", "").strip().upper()
        new_service_date = data.get("ServiceDate", "").strip()

        if not all([v_num, new_service_date]):
            return jsonify({"error": "VehicleNumber and ServiceDate are required."}), 400

        try:
            datetime.datetime.strptime(new_service_date, "%Y-%m-%d")
        except ValueError:
            return jsonify({"error": "Invalid date format. Use YYYY-MM-DD."}), 400

        with get_db() as conn:
            row = conn.execute(
                "SELECT * FROM vehicles WHERE VehicleNumber = ?", (v_num,)
            ).fetchone()
            if not row:
                return jsonify({"error": f"Vehicle '{v_num}' is not registered."}), 404

            # Service date must not pre-date the existing last service
            prev_date = datetime.datetime.strptime(row["LastServiceDate"], "%Y-%m-%d").date()
            new_date  = datetime.datetime.strptime(new_service_date, "%Y-%m-%d").date()
            if new_date < prev_date:
                return jsonify({
                    "error": (f"Service date cannot be before the previous service date "
                              f"({row['LastServiceDate']}).")
                }), 400

            next_service = calculate_next_service(new_service_date)

            # Update vehicle record
            conn.execute(
                """UPDATE vehicles
                   SET LastServiceDate = ?, NextServiceDate = ?
                   WHERE VehicleNumber = ?""",
                (new_service_date, next_service, v_num)
            )

            # Append service history record
            conn.execute(
                "INSERT INTO service_history (VehicleNumber, ServiceDate) VALUES (?, ?)",
                (v_num, new_service_date)
            )

            updated_row = conn.execute(
                "SELECT * FROM vehicles WHERE VehicleNumber = ?", (v_num,)
            ).fetchone()
            count = conn.execute(
                "SELECT COUNT(*) FROM service_history WHERE VehicleNumber = ?", (v_num,)
            ).fetchone()[0]

        return jsonify(format_vehicle(updated_row, count)), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/vehicles/<vehicle_number>/history", methods=["GET"])
def get_vehicle_history(vehicle_number):
    """Return all service history records for a specific vehicle, newest first."""
    try:
        v_num = vehicle_number.strip().upper()
        with get_db() as conn:
            rows = conn.execute(
                """SELECT VehicleNumber, ServiceDate
                   FROM service_history
                   WHERE VehicleNumber = ?
                   ORDER BY ServiceDate DESC""",
                (v_num,)
            ).fetchall()
        return jsonify([dict(r) for r in rows]), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/vehicles/<vehicle_number>/sms", methods=["POST"])
def trigger_sms(vehicle_number):
    """Dispatch an SMS reminder via Twilio for the given vehicle."""
    try:
        v_num = vehicle_number.strip().upper()
        with get_db() as conn:
            row = conn.execute(
                "SELECT * FROM vehicles WHERE VehicleNumber = ?", (v_num,)
            ).fetchone()

        if not row:
            return jsonify({"error": f"Vehicle '{v_num}' not found."}), 404

        _, status = get_remaining_days_and_status(row["NextServiceDate"])
        body = (
            f"Hi {row['OwnerName']}, your vehicle {row['VehicleNumber']} "
            f"is due for service on {row['NextServiceDate']}. "
            f"Status: {status}. Please schedule a service!"
        )

        success = send_sms(row["PhoneNumber"], body)
        if success:
            return jsonify({
                "message": f"SMS sent successfully to {row['OwnerName']} at {row['PhoneNumber']}!"
            }), 200
        else:
            return jsonify({
                "error": (
                    "Failed to send SMS. Twilio credentials may not be configured. "
                    "Set TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, and TWILIO_FROM_NUMBER "
                    "as environment variables."
                )
            }), 500

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/vehicles/<vehicle_number>/report", methods=["POST"])
def generate_report(vehicle_number):
    """Generate a PDF service report for a vehicle and return its download URL."""
    try:
        v_num = vehicle_number.strip().upper()
        with get_db() as conn:
            row = conn.execute(
                "SELECT * FROM vehicles WHERE VehicleNumber = ?", (v_num,)
            ).fetchone()
            if not row:
                return jsonify({"error": f"Vehicle '{v_num}' not found."}), 404

            history_rows = conn.execute(
                "SELECT VehicleNumber, ServiceDate FROM service_history WHERE VehicleNumber = ?",
                (v_num,)
            ).fetchall()
            count = len(history_rows)

        vehicle_dict = {
            "VehicleNumber":   row["VehicleNumber"],
            "OwnerName":       row["OwnerName"],
            "VehicleType":     row["VehicleType"],
            "PhoneNumber":     row["PhoneNumber"],
            "LastServiceDate": row["LastServiceDate"],
            "NextServiceDate": row["NextServiceDate"],
            "TotalServices":   count
        }
        history_list = [dict(h) for h in history_rows]

        success = generate_pdf_report(vehicle_dict, history_list)
        if success:
            return jsonify({
                "message":      "PDF Report generated successfully!",
                "download_url": f"/reports/report_{v_num}.pdf"
            }), 200
        else:
            return jsonify({
                "error": "Failed to generate PDF. Ensure 'reportlab' is installed: pip install reportlab"
            }), 500

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/reports/<path:filename>", methods=["GET"])
def download_report(filename):
    """Serve a generated PDF report for download."""
    abs_reports_dir = os.path.abspath(REPORTS_DIR)
    safe_path = os.path.join(abs_reports_dir, filename)
    if not safe_path.startswith(abs_reports_dir):
        abort(403)
    return send_from_directory(abs_reports_dir, filename, as_attachment=True)


# ─── Entry Point ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    init_db()          # Create DB + tables if they do not exist
    print("=" * 60)
    print("  AutoKeep - Vehicle Service Reminder System")
    print("  Backend running at: http://127.0.0.1:5000")
    print("  Open the above URL in your browser to use the app.")
    print("=" * 60)
    app.run(host="127.0.0.1", port=5000, debug=True)
