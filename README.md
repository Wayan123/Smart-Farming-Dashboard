# Smart Farming Dashboard

Demo full-stack dependency-free untuk dashboard Smart Farming / IoT Irrigation.

## Akses Lokal

- URL lokal: http://127.0.0.1:8797
- Password disimpan di `.env` lokal dan tidak ikut commit.

Buat konfigurasi lokal dari template:

```bash
cp .env.example .env
# Edit SMART_FARM_PASSWORD di .env sebelum aplikasi diekspos ke publik.
```

Jalankan server:

```bash
cd Smart-Farming
./run.sh
```

Atau override lewat environment variable:

```bash
SMART_FARM_PASSWORD='password-baru' ./run.sh
```

## Fitur Demo

- Login password dengan cookie session.
- Dashboard status sistem, mode AUTO, peta zona, sensor, pompa, alert, node LoRa, grafik soil moisture.
- API dummy realtime yang mensimulasikan perubahan soil moisture, RSSI, baterai, rainfall, dan fungal risk.
- Kontrol manual ON/OFF zona dan pompa dengan confirmation dialog.
- Form tambah/edit zona/relay.
- Form rule builder IF/THEN dengan operator AND/OR.
- Parameter sistem yang bisa disimpan ke state backend runtime.
- Data log/audit command dan export CSV dari frontend.

## Struktur

```text
Smart-Farming/
  backend/server.py
  frontend/index.html
  frontend/styles.css
  frontend/app.js
  .env.example
  .gitignore
  run.sh
```

## API Ringkas

- `GET /api/health` public health check.
- `POST /api/login` login dengan `SMART_FARM_PASSWORD`.
- `POST /api/logout` logout session.
- `GET /api/dashboard` data dashboard, wajib login.
- `POST /api/command` simulasi command valve/pompa, wajib login.
- `POST /api/zones` simpan zona/relay dummy, wajib login.
- `POST /api/rules` simpan rule dummy, wajib login.
- `POST /api/parameters` simpan parameter runtime, wajib login.

## Catatan Security

- `.env` berisi password lokal dan sengaja diabaikan Git.
- Jangan commit token, password, log tunnel, atau konfigurasi produksi.
- Demo ini belum memakai HTTPS bawaan, database permanen, rate limit, atau user management multi-role.
- Untuk deployment publik permanen, gunakan reverse proxy HTTPS, secret manager, rate limiting, audit log persisten, dan database.

## Catatan

Data masih dummy/in-memory untuk simulasi. Jika server restart, perubahan runtime akan kembali ke default. Untuk produksi, perlu database, HTTPS, user management, audit log permanen, dan integrasi MQTT/HTTP ke gateway ESP32/LoRa.
