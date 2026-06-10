from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import pymysql
import oracledb
from datetime import datetime
from dotenv import load_dotenv
import os
import logging
from logging.handlers import RotatingFileHandler

load_dotenv()

# ── Setup Logging ──
os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        RotatingFileHandler("logs/app.log", maxBytes=5*1024*1024, backupCount=10, encoding="utf-8"),
        logging.StreamHandler()
    ]
)
log = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)

# ── MySQL Config ──
DB_CONFIG = {
    "host":     os.getenv("DB_HOST", "localhost"),
    "port":     int(os.getenv("DB_PORT", 3307)),
    "user":     os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
    "database": os.getenv("DB_NAME"),
    "charset":  "utf8mb4"
}

def get_conn():
    return pymysql.connect(**DB_CONFIG)

# ── Oracle SAP Config ──
def get_sap_conn():
    return oracledb.connect(
        user=os.getenv("SAP_USER"),
        password=os.getenv("SAP_PASSWORD"),
        dsn=f"{os.getenv('SAP_HOST')}:{os.getenv('SAP_PORT')}/{os.getenv('SAP_SERVICE')}",
        tcp_connect_timeout=5  # ← timeout 5 วินาที
    )
# ── Static Files ──
@app.route("/")
def index():
    return send_from_directory(".", "index.html")

@app.route("/style.css")
def style():
    return send_from_directory(".", "style.css")

# ── API: ดึงรายชื่อสาขา ──
@app.route("/api/cpb/branches", methods=["GET"])
def get_branches():
    try:
        conn = get_sap_conn()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT VKGRP, BEZEI 
            FROM TVKGR 
            WHERE BEZEI LIKE '%DS%' 
            AND STATUS = 'Y'
            ORDER BY BEZEI
        """)
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify([
            {"VKGRP": r[0], "BEZEI": r[1]} for r in rows
        ]), 200
    except Exception as e:
        log.error(f"[SAP ERROR] ❌ {e}")
        # ── Fallback hardcode ถ้า Oracle ไม่ได้ ──
        branches = [
            {"VKGRP": "303", "BEZEI": "DS. เซ็นทรัลเวิลด์"},
            {"VKGRP": "319", "BEZEI": "DS. บางแค"},
            {"VKGRP": "301", "BEZEI": "DS. บิ๊กซีรัชดาภิเษก"},
            {"VKGRP": "318", "BEZEI": "DS. พระราม2"},
            {"VKGRP": "322", "BEZEI": "DS. รังสิต"},
            {"VKGRP": "326", "BEZEI": "DS.BTS ชิดลม"},
            {"VKGRP": "324", "BEZEI": "DS.BTS ศาลาแดง"},
            {"VKGRP": "328", "BEZEI": "DS.BTS สยาม"},
            {"VKGRP": "327", "BEZEI": "DS.BTS อารีย์"},
            {"VKGRP": "306", "BEZEI": "DS.CDC"},
            {"VKGRP": "312", "BEZEI": "DS.HP พระราม 2"},
            {"VKGRP": "325", "BEZEI": "DS.SBBI ชลบุรี"},
            {"VKGRP": "310", "BEZEI": "DS.โคราช"},
            {"VKGRP": "311", "BEZEI": "DS.บางนา"},
            {"VKGRP": "305", "BEZEI": "DS.ปิ่นเกล้า"},
            {"VKGRP": "323", "BEZEI": "DS.พัทยา"},
            {"VKGRP": "307", "BEZEI": "DS.ฟิวเจอร์"},
            {"VKGRP": "314", "BEZEI": "DS.แฟชั่น"},
            {"VKGRP": "304", "BEZEI": "DS.ภูเก็ต"},
            {"VKGRP": "320", "BEZEI": "DS.รัชดา2"},
            {"VKGRP": "315", "BEZEI": "DS.ราชพฤกษ์"},
            {"VKGRP": "316", "BEZEI": "DS.เวสต์เกท"},
        ]
        return jsonify(branches), 200

# ── API: Register ──
@app.route("/api/cpb/register", methods=["POST", "OPTIONS"])
def register():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200
    try:
        d = request.get_json()

        log.info("=" * 50)
        log.info("[REGISTER] รับข้อมูลเข้ามา:")
        log.info(f"  full_name        : {d.get('full_name')}")
        log.info(f"  tel              : {d.get('tel')}")
        log.info(f"  cust_id          : {d.get('cust_id')}")
        log.info(f"  purpose          : {d.get('purpose')}")
        log.info(f"  purpose_extra    : {d.get('purpose_extra')}")
        log.info(f"  project_name     : {d.get('project_name')}")
        log.info(f"  project_location : {d.get('project_location')}")
        log.info(f"  usage_type       : {d.get('usage_type')}")
        log.info(f"  coupon_code      : {d.get('coupon_code')}")
        log.info(f"  coupon_value     : {d.get('coupon_value')}")
        log.info(f"  branch_id        : {d.get('branch_id')}")
        log.info(f"  branch_name      : {d.get('branch_name')}")
        log.info("=" * 50)

        conn = get_conn()
        cursor = conn.cursor()

        # ── เช็คเบอร์ซ้ำ ──
        cursor.execute(
            "SELECT id, coupon_code FROM clds_cpb_registration WHERE tel = %s LIMIT 1",
            (d.get("tel", ""),)
        )
        existing = cursor.fetchone()
        if existing:
            log.info(f"[SKIP] เบอร์ {d.get('tel')} ลงทะเบียนแล้ว coupon={existing[1]}")
            cursor.close()
            conn.close()
            return jsonify({"status": "already_registered", "coupon_code": existing[1]}), 200

        # ── INSERT ──
        sql = """
            INSERT INTO clds_cpb_registration (
                line_uuid, line_name, cust_id,
                full_name, tel,
                purpose, purpose_extra,
                project_name, project_location,
                usage_type,
                coupon_code, coupon_value,
                branch_id, branch_name,
                created_at
            ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """
        values = (
            d.get("line_uuid", ""),
            d.get("line_name", ""),
            d.get("cust_id", ""),
            d.get("full_name", ""),
            d.get("tel", ""),
            d.get("purpose", ""),
            d.get("purpose_extra", ""),
            d.get("project_name", ""),
            d.get("project_location", ""),
            d.get("usage_type", ""),
            d.get("coupon_code", ""),
            d.get("coupon_value", 0),
            d.get("branch_id", ""),
            d.get("branch_name", ""),
            datetime.now()
        )

        cursor.execute(sql, values)
        conn.commit()

        log.info(f"[DB] INSERT สำเร็จ ✅ coupon={d.get('coupon_code')} tel={d.get('tel')}")

        cursor.close()
        conn.close()

        return jsonify({"status": "success"}), 200

    except Exception as e:
        log.error(f"[ERROR] ❌ {e}", exc_info=True)
        return jsonify({"status": "error", "message": str(e)}), 500

if __name__ == "__main__":
    log.info("[START] Flask running on port 7071")
    log.info(f"[DB] host={os.getenv('DB_HOST')} db={os.getenv('DB_NAME')} user={os.getenv('DB_USER')}")
    app.run(host="0.0.0.0", port=7071, debug=True)