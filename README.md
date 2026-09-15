# FleetMX

FleetMX is a comprehensive fleet management platform consisting of a Python/FastAPI backend, a React web frontend for Admins/Managers, and a React Native (Expo) mobile app for Drivers.

## 1. Running the Backend (FastAPI)

The backend uses Python 3, FastAPI, SQLAlchemy, and Alembic for database migrations. It currently uses a local SQLite database (`local.db`) for development.

```bash
cd backend

# Create a virtual environment and activate it
python -m venv venv
source venv/bin/activate  # On Windows use: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run database migrations
alembic upgrade head

# (Optional) Seed the database with default roles and an initial SuperAdmin
python app/seed.py

# Start the server
uvicorn app.main:app --reload --port 8000
```
*The backend will be running at `http://127.0.0.1:8000`. You can view the API documentation at `http://127.0.0.1:8000/docs`.*

### Environment Variables
You will need a `.env` file in the `backend/` directory. Use the provided `.env.example` as a template. If you don't provide Cloudinary or SendGrid keys, the system will fall back to local "DEV MODE" and print emails/uploads to the console.

## 2. Running the Web Frontend (React + Vite)

The web frontend is built with React, Vite, and TypeScript.

```bash
cd frontend

# Install dependencies
npm install

# Start the development server
npm run dev
```
*The frontend will be running at `http://localhost:5173` (or the port specified in your terminal).*

## 3. Running the Mobile App (Expo)

The driver mobile application is built using React Native and Expo.

```bash
cd mobile

# Install dependencies
npm install

# Start the Expo bundler
npx expo start
```
*This will open the Expo developer tools in your terminal. You can press `i` to open in an iOS Simulator, `a` to open in an Android Emulator, or scan the QR code with the Expo Go app on your physical device.*

> **Note:** The mobile app looks for the backend at the local IP address or `localhost:8000`. You may need to update the API base URL in `mobile/src/api/client.ts` depending on whether you are using a physical device or a simulator.
