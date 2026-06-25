# IoT Smart House & HEMS Real-Time Monitoring System
### ~ ECHONET Lite Device Definition Extension & Real-Time Web Dashboard ~

This project is a real-time monitoring and dashboard system for an IoT Smart House and HEMS (Home Energy Management System). It was developed as a graduation capstone project for the **Fourth Industrial Revolution (4IR) Skill Acquisition Course**, a specialized practical training program regulated by the Ministry of Health, Labour and Welfare of Japan.

Going beyond a simple combination of existing tools, this project involves **analyzing and extending the internal device definition files (MRA data)** of the **"ECHONET Lite Device Emulator"** developed by the Smart House Research Center at Kanagawa Institute of Technology (KAIT) to independently implement a custom "Load Sensor" (weight sensor) that was not natively supported.

The system establishes a robust data pipeline: real-time device data emitted from the emulator is parsed via **Node-RED (Gateway)**, processed through a **Django (Backend)**, and instantly pushed to the **HTML/JS (Frontend)** using **WebSocket dual-way communication**, replicating the dynamic behavior of an actual smart home environment directly in the web browser.

## 🌟 Key Features & Technical Strengths

### 1. MRA Dictionary Analysis & Custom Device Implementation (Load Sensor)
- To simulate a "Load Sensor" for monitoring detergent levels, the internal structure of the emulator's definition file (`definitions.json`) was reverse-engineered and expanded.
- Successfully built a custom emulation environment capable of outputting weight properties. This showcases a strong **problem-solving capability to engineer necessary verification environments** rather than relying solely on out-of-the-box features.

### 2. Deep Integration with Industry Standard "ECHONET Lite"
- Designed a scalable data model fully compliant with `ECHONET Lite`, the mandatory standard for HEMS in Japan.
- Implemented the `raw_eoj` field in the master database to map major EOJ (ECHONET Object) codes, such as Storage Batteries (`0x027D`), Smart Meters (`0x0288`), Solar Power Generation (`0x0279`), and various smart home appliances, ensuring production-ready data architectures.

### 3. Advanced Binary Parsing at the IoT Gateway Layer (Node-RED)
- Implemented real-time processing of raw ECHONET Lite WebSocket streams using JavaScript inside Node-RED.
- Solved complex binary manipulations including **"Two's Complement handling"** for negative values (enabling negative temperature metrics and identifying battery charge/discharge directions) and 0.1x scaling logic.
- Demonstrated production-grade troubleshooting by implementing guard clauses to prevent property data conflict between sensors and home appliances (as documented in the flow comments).

### 4. Intuitive "Home Map UI" Rendered via Inline SVG (`overview.html`)
- Completely custom-built the house layout (1F, 2F, loft, and individual rooms) along with energy equipment icons using **Inline SVG**.
- Achieved rich visual telemetry, such as dynamically changing SVG element fill colors (Gray ⇄ Red) based on real-time human motion detection signals.

### 5. Time-Series Visualization & Automated Inventory Alerts (`dashboard.html`)
- Utilized `Chart.js` to render fluid line charts displaying weight metrics streaming from the custom load sensor.
- Implemented critical business logic, including a 30-second threshold **"Keep-Alive / Alive Monitoring function"** to flag offline devices, and a 3-tier inventory algorithm that triggers `WARNING` or `ALARM` states when detergent levels drop below specified thresholds.

---

## 🛠️ Tech Stack

### IoT Data Source & Emulator
- **KAIT ECHONET Lite Device Emulator (Custom Extended Version)**
  - Simulated solar generation, smart meters, storage batteries, environment sensors, and appliances via a hacked `definitions.json`.

### IoT Gateway Layer
- **Node-RED** (Stream ingestion, ECHONET Lite binary parsing, and multi-output routing)

### Backend (Server-Side)
- **Python 3.14**
- **Django 6.0.5**
- **Django Channels (Daphne)** (ASGI Server handling high-throughput, low-latency WebSocket broadcasts)
- **PostgreSQL** (Production-ready Relational Database)

### Frontend (UI/UX)
- **HTML5 / CSS3** (Custom Inline SVG Telemetry Map)
- **JavaScript (Vanilla JS)** (WebSocket event handling, Dynamic DOM manipulation, and a 3-second auto-reconnection fail-safe mechanism)
- **Bootstrap 5** / **Chart.js**

---

## 📊 System Architecture & Data Flow

```text
[ KAIT Device Emulator (*Custom Extended) ] 
       ↓ (WebSocket: Raw Hex/Binary Streams)
[ Node-RED (IoT Gateway) ] ※iot_gateway/flows.json
       ↓ ・JSON Parsing & Event Verification
       ↓ ・ECHONET Lite Decryption (Two's Complement, Scale Adjustment)
       ↓ ・Conflict Prevention Logic & Multi-Routing
       ↓ (HTTP POST: Cleansed JSON Payloads)
[ Django Backend (API) ]   → Save time-series logs to PostgreSQL
       ↓                     → Calculate Keep-Alive & Inventory Alert states
       ↓ (Django Channels / WebSocket Broadcast)
[ Web Browser (Frontend) ]
       ├── My Sweet House (overview.html): Real-time Inline SVG color/value mapping
       └── IoT Dashboard (dashboard.html): Dynamic time-series line charts via Chart.js


⚙️ Setup & Installation

Detailed procedures to reproduce this system setup in a third-party environment.
1. Prerequisites

Ensure the following software is installed on your local PC:

    Python 3.14

    PostgreSQL (pgAdmin is optional)

    Node.js and npm

    Node-RED

    KAIT ECHONET Lite Device Emulator

2. Virtual Environment Setup & Dependencies Installation

Open your terminal in the root directory of the project and execute the following commands in order:


# 1. Create a virtual environment (venv)

```powershell
# 1. Create a virtual environment (venv)
python -m venv venv

# 2. Activate the virtual environment (For Windows)
.\venv\Scripts\activate
# * For Mac/Linux: source venv/bin/activate

# 3. Install required libraries
pip install -r requirements.txt
```

3. Create Environment Variables File (.env)

The actual .env file is excluded from Git for security reasons.

    Copy the provided example file to create your local environment file:

```powershell
Copy-Item iot_dcs_dashboard\.env.example iot_dcs_dashboard\.env
```

Generate a new Django secret key:

```powershell
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Open iot_dcs_dashboard/.env and configure the following values:

```env
DJANGO_SECRET_KEY=your_generated_secret_key_here
DB_NAME=iot_dcs_dashboard
DB_USER=postgres
DB_PASSWORD=your_postgresql_password_here
DB_HOST=127.0.0.1
DB_PORT=5432
```

(Note: Never commit the actual .env file to Git)

4. Create Database in PostgreSQL

Open your PostgreSQL terminal using psql or pgAdmin and create the database:

```powershell
CREATE DATABASE iot_dcs_dashboard;
```

5. Run Database Migrations & Create Superuser

Move to the Django project directory and apply the schema setups:

```powershell
# Move to the project directory
cd iot_dcs_dashboard

# Apply the database migrations
python manage.py migrate

# Create an administrator account (Follow the interactive prompts)
python manage.py createsuperuser
```

6. Start the Django Development Server

```powershell
python manage.py runserver
```
Open the following address in your browser:

```text
[http://127.0.0.1:8000](http://127.0.0.1:8000)
```

🔌 Peripheral Emulator Integration Steps
1. Configure the ECHONET Lite Device Emulator

This repository contains customized device definitions and configuration assets, including the custom load-sensor extension.

    Obtain and prepare the KAIT ECHONET Lite Device Emulator.

    Open the root directory of the emulator.

    Copy the conf and data folders from this repository's emulator_patch directory.

    Paste and overwrite them in the emulator root directory where index.js is located.

    Start the emulator: 
    
    ```powershell
    npm start
    ```

2. Import Node-RED (IoT Gateway) Flow

    1. Start Node-RED from your terminal:

    ```powershell
    node-red
    ````

    2. Open the Node-RED flow editor in your browser (typically http://127.0.0.1:1880).

    3. Select Import from the top-right menu and paste the entire contents of iot_gateway/flows.json from this repository.

    4. Review the endpoint settings to ensure they match your local environment.

    5. Click the Deploy button to initiate real-time ECHONET Lite stream parsing and HTTP POST data transmission to the Django backend.

📄 License

This project itself is licensed under the MIT License.
Acknowledgments & Credits

This system utilizes and extends the ECHONET Lite Device Emulator (elemu) developed by the Smart House Research Center at Kanagawa Institute of Technology (KAIT). We express our deep gratitude to KAIT for their valuable open-source contribution to the HEMS and smart house developer community.

    Original Repository: KAIT-HEMS/elemu

