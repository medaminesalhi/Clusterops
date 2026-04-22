import os
from pathlib import Path
from datetime import datetime,timedelta 

from dotenv import load_dotenv
from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from pymongo import MongoClient
from services.ssh_service import SSHCreds, SSHRunner
from services.diagnostics_service import (
    get_ssh_suggestions,
    get_host_check_suggestions,
)
from services.host_check_service import build_host_check_result
from services.infrastructure_service import validate_infrastructure
from services.services_service import validate_services
from services.validation_service import validate_final_configuration
from routes.deployment_files_routes import deployment_files_bp
from routes.deployment_routes import deployment_bp
from routes.auth_routes import auth_bp
from routes.admin_routes import admin_bp
from routes.healthcare_routes import healthcare_bp
from utils.logger import backend_logger
from routes.dashboard_routes import dashboard_bp
from routes.support_routes import support_bp
from routes.admin_dashboard_routes import admin_dashboard_bp
from routes.advanced_monitoring_routes import advanced_monitoring_bp
from routes.admin_clusters_routes import admin_clusters_bp
from routes.admin_support_routes import admin_support_bp

load_dotenv()

app = Flask(__name__)
CORS(app)

LOG_DIR = Path("logs")
LOG_FILE = LOG_DIR / "audit.log"

# Config Mongo / JWT
app.config["MONGO_URI"] = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
app.config["DB_NAME"] = os.getenv("DB_NAME", "clusterops_db")
app.config["JWT_SECRET_KEY"] = os.getenv("JWT_SECRET_KEY", "change-this-super-secret-key")

# Config Mail Brevo
app.config["MAIL_SERVER"] = os.getenv("MAIL_SERVER")
app.config["MAIL_PORT"] = int(os.getenv("MAIL_PORT", 587))
app.config["MAIL_USERNAME"] = os.getenv("MAIL_USERNAME")
app.config["MAIL_PASSWORD"] = os.getenv("MAIL_PASSWORD")
app.config["MAIL_USE_TLS"] = os.getenv("MAIL_USE_TLS", "true").lower() == "true"
app.config["MAIL_USE_SSL"] = os.getenv("MAIL_USE_SSL", "false").lower() == "true"
app.config["MAIL_DEFAULT_SENDER"] = os.getenv("MAIL_DEFAULT_SENDER")
app.config["JWT_ACCESS_TOKEN_EXPIRES"] = timedelta(days=7)
jwt = JWTManager(app)

mongo_uri = os.getenv("MONGO_URI")
db_name = os.getenv("DB_NAME", "clusterops_db")

mongo_client = MongoClient(mongo_uri)
db = mongo_client[db_name]

app.config["DB"] = db
backend_logger.configure_db(db)
# Blueprints
app.register_blueprint(deployment_bp)
app.register_blueprint(auth_bp, url_prefix="/api/auth")
app.register_blueprint(admin_bp, url_prefix="/api/admin")
app.register_blueprint(dashboard_bp)
app.register_blueprint(support_bp)
app.register_blueprint(deployment_files_bp)
app.register_blueprint(healthcare_bp)
app.register_blueprint(advanced_monitoring_bp)
app.register_blueprint(admin_dashboard_bp)
app.register_blueprint(admin_clusters_bp)
app.register_blueprint(admin_support_bp)


def write_log(action: str, ip: str, user: str, status: str, code: str | int, detail: str = ""):
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] ACTION={action} IP={ip} USER={user} STATUS={status} CODE={code} DETAIL={detail}\n"
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line)


def build_runner(data: dict) -> SSHRunner:
    creds = SSHCreds(
        ip=(data.get("ip") or "").strip(),
        user=(data.get("user") or "").strip(),
        password=data.get("password", "")
    )
    return SSHRunner(creds)


@app.get("/api/health")
def health():
    return jsonify({
        "ok": True,
        "message": "Backend running",
        "deploymentEngine": {
            "vmProvisioning": "Vagrant",
            "configurationEngine": "Ansible"
        }
    })


@app.post("/api/ssh/test")
def ssh_test():
    data = request.get_json() or {}

    try:
        runner = build_runner(data)

        script = r"""
$ProgressPreference = 'SilentlyContinue'
Write-Output ("COMPUTERNAME=" + $env:COMPUTERNAME)
Write-Output ("USER=" + (whoami))
exit 0
"""
        out, err, code = runner.run_powershell_encoded(script)

        write_log(
            action="SSH_TEST",
            ip=data.get("ip", ""),
            user=data.get("user", ""),
            status="OK" if code == 0 else "ERROR",
            code=code,
            detail="SSH test"
        )

        return jsonify({
            "ok": code == 0,
            "stdout": out,
            "stderr": err,
            "code": code,
            "suggestions": [] if code == 0 else get_ssh_suggestions(err or "SSH test failed")
        })

    except Exception as e:
        error_text = str(e)

        write_log(
            action="SSH_TEST",
            ip=data.get("ip", ""),
            user=data.get("user", ""),
            status="ERROR",
            code="EXCEPTION",
            detail=error_text
        )

        return jsonify({
            "ok": False,
            "error": error_text,
            "suggestions": get_ssh_suggestions(error_text)
        }), 400


@app.post("/api/host/check")
def host_check():
    data = request.get_json() or {}

    try:
        runner = build_runner(data)

        script = r"""
$ProgressPreference = 'SilentlyContinue'

$vagrantCmd = Get-Command vagrant -ErrorAction SilentlyContinue
if ($vagrantCmd) {
  Write-Output "VAGRANT_OK=True"
  $vagrantVersion = (vagrant --version)
  Write-Output ("VAGRANT_VERSION=" + $vagrantVersion)
} else {
  Write-Output "VAGRANT_OK=False"
  Write-Output "VAGRANT_VERSION=Non détecté"
}

$vboxCmd = Get-Command VBoxManage -ErrorAction SilentlyContinue
if (-not $vboxCmd) {
  $possible = @(
    "C:\Program Files\Oracle\VirtualBox",
    "C:\Program Files (x86)\Oracle\VirtualBox"
  )
  foreach ($p in $possible) {
    if (Test-Path $p) { $env:Path += ";" + $p }
  }
  $vboxCmd = Get-Command VBoxManage -ErrorAction SilentlyContinue
}

if ($vboxCmd) {
  Write-Output "VIRTUALBOX_OK=True"
  $vbVersion = (VBoxManage --version)
  Write-Output ("VIRTUALBOX_VERSION=" + $vbVersion)
} else {
  Write-Output "VIRTUALBOX_OK=False"
  Write-Output "VIRTUALBOX_VERSION=Non détecté"
}

$ansibleCmd = Get-Command ansible-playbook -ErrorAction SilentlyContinue
if ($ansibleCmd) {
  Write-Output "ANSIBLE_OK=True"
  $ansibleVersion = (ansible-playbook --version | Select-Object -First 1)
  Write-Output ("ANSIBLE_VERSION=" + $ansibleVersion)
} else {
  Write-Output "ANSIBLE_OK=False"
  Write-Output "ANSIBLE_VERSION=Non détecté"
}

$os = Get-CimInstance Win32_OperatingSystem
$totalRamGb = [math]::Round(($os.TotalVisibleMemorySize / 1MB), 2)
$freeRamGb = [math]::Round(($os.FreePhysicalMemory / 1MB), 2)
Write-Output ("RAM_TOTAL_GB=" + $totalRamGb)
Write-Output ("RAM_FREE_GB=" + $freeRamGb)

$cpuCores = (Get-CimInstance Win32_Processor | Measure-Object -Property NumberOfCores -Sum).Sum
Write-Output ("CPU_CORES=" + $cpuCores)

$disk = Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='C:'"
$diskFreeGb = [math]::Round(($disk.FreeSpace / 1GB), 2)
Write-Output ("DISK_FREE_GB=" + $diskFreeGb)

exit 0
"""
        out, err, code = runner.run_powershell_encoded(script)

        result = build_host_check_result(out, err, code)
        result["suggestions"] = get_host_check_suggestions(result)

        write_log(
            action="HOST_CHECK",
            ip=data.get("ip", ""),
            user=data.get("user", ""),
            status="OK" if result["ok"] else "WARNING",
            code=code,
            detail="Host check completed"
        )

        return jsonify(result)

    except Exception as e:
        error_text = str(e)

        write_log(
            action="HOST_CHECK",
            ip=data.get("ip", ""),
            user=data.get("user", ""),
            status="ERROR",
            code="EXCEPTION",
            detail=error_text
        )

        return jsonify({
            "ok": False,
            "error": error_text,
            "suggestions": get_ssh_suggestions(error_text)
        }), 400


@app.post("/api/infrastructure/validate")
def infrastructure_validate():
    data = request.get_json() or {}

    try:
        result = validate_infrastructure(data)
        return jsonify(result)
    except Exception as e:
        return jsonify({
            "ok": False,
            "error": str(e),
            "errors": ["Erreur interne pendant la validation de l’infrastructure."],
            "warnings": [],
            "suggestions": ["Vérifiez les données envoyées par le frontend."]
        }), 400


@app.post("/api/services/validate")
def services_validate():
    data = request.get_json() or {}

    try:
        result = validate_services(data)
        return jsonify(result)
    except Exception as e:
        return jsonify({
            "ok": False,
            "error": str(e),
            "errors": ["Erreur interne pendant la validation des services."],
            "warnings": [],
            "suggestions": ["Vérifiez les données envoyées par le frontend."]
        }), 400


@app.post("/api/validation/final")
def final_validation():
    data = request.get_json() or {}

    try:
        result = validate_final_configuration(data)
        return jsonify(result)
    except Exception as e:
        return jsonify({
            "ok": False,
            "readyToDeploy": False,
            "summary": "Erreur interne pendant la validation finale.",
            "errors": [str(e)],
            "warnings": [],
            "validationItems": []
        }), 400


@app.route("/")
def home():
    return {"message": "Backend ClusterOps running"}


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)