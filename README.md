# Order Routing API

A FastAPI-based delivery order routing system that assigns orders to suitable available drivers and trucks while enforcing operational, capacity, safety, and delivery constraints.

## Features

- Automatic driver and truck assignment.
- Weight and volume capacity validation.
- Refrigerated truck validation.
- Hazmat truck and driver certification checks.
- HMV licence validation for heavy vehicles.
- Driver and truck depot matching.
- Maximum 9-hour daily driving limit.
- Maximum 100 km pickup distance from depot.
- Express-priority batch order routing.
- Assignment cancellation and completion.
- SQLite persistence for assignments and driver hours.
- REST API with Swagger documentation.
- Automated tests using pytest.

## Technology Stack

- Python 3.11
- FastAPI
- Uvicorn
- Pandas
- SQLite
- Pytest
- HTTPX

## Project Structure

```text
order-routing-api/
├── app/
│   ├── main.py
│   ├── router.py
│   ├── data_loader.py
│   ├── geo.py
│   └── database.py
├── data/
│   ├── drivers.csv
│   ├── trucks.csv
│   └── orders.csv
├── tests/
│   ├── test_api.py
│   └── test_router.py
├── docs/
│   └── DATA_DICTIONARY.md
├── ASSIGNMENT.md
├── requirements.txt
├── .gitignore
└── README.md
```

## Installation and Setup

### 1. Clone the repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd order-routing-api
```

### 2. Create a virtual environment

```powershell
python -m venv .venv
```

### 3. Activate the environment

```powershell
.venv\Scripts\Activate.ps1
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Start the API

```bash
uvicorn app.main:app --reload
```

The API runs at:

`http://127.0.0.1:8000`

## API Documentation

Swagger UI:

`http://127.0.0.1:8000/docs`

ReDoc:

`http://127.0.0.1:8000/redoc`

## API Endpoints

| Method | Endpoint                           | Description            |
| ------ | ---------------------------------- | ---------------------- |
| GET    | `/health`                          | Check API health       |
| GET    | `/drivers`                         | List drivers           |
| GET    | `/drivers?available_only=true`     | List available drivers |
| GET    | `/trucks`                          | List trucks            |
| GET    | `/trucks?available_only=true`      | List available trucks  |
| POST   | `/orders/route`                    | Route a single order   |
| POST   | `/orders/route-batch`              | Route multiple orders  |
| GET    | `/assignments`                     | List assignments       |
| GET    | `/assignments/{order_id}`          | Get an assignment      |
| DELETE | `/assignments/{order_id}`          | Cancel an assignment   |
| POST   | `/assignments/{order_id}/complete` | Complete an assignment |

## Example API Request

Send a POST request to:

`http://127.0.0.1:8000/orders/route`

Example JSON:

```json
{
  "order_id": "TEST1001",
  "customer": "Test Customer",
  "pickup_lat": 19.0625,
  "pickup_lon": 72.8046,
  "drop_lat": 19.8629,
  "drop_lon": 73.0565,
  "weight_kg": 1500,
  "volume_m3": 10,
  "temp_controlled": false,
  "hazmat": false,
  "priority": "standard"
}
```

## Routing Rules

The routing engine checks the following hard constraints before selecting a driver and truck:

1. Truck must be available.
2. Driver must be on duty.
3. Driver and truck must not be assigned to another active order.
4. Truck must have sufficient weight capacity.
5. Truck must have sufficient volume capacity.
6. Temperature-controlled orders require refrigerated trucks.
7. Hazmat orders require hazmat-approved trucks and certified drivers.
8. Trucks with GVW above 7,500 kg require an HMV licence.
9. Driver and truck must belong to the same depot.
10. Daily driving hours plus estimated trip hours must not exceed 9 hours.
11. Pickup must be within 100 km of the depot.

## Trip Time Calculation

The Haversine formula is used to calculate geographical distance.

Estimated trip time:

```text
Trip Hours =
(Depot-to-Pickup Distance + Pickup-to-Drop Distance) / 40
+ 0.5 hours
```

Assumptions:

- Average speed: 40 km/h.
- Additional operational time: 30 minutes.

## Scoring Approach

Only combinations that pass all hard constraints are considered.

Valid combinations are evaluated using:

- Weight capacity utilization.
- Volume capacity utilization.
- Driver rating.
- Express-order priority.

The candidate with the lowest calculated score is selected.

## Persistence and Reliability

SQLite stores assignment details and driver daily driving hours.

The application loads saved assignments and driver hours when it starts.

The API also includes input validation, repeated-request handling, assignment cancellation, assignment completion, and thread-level synchronization.

## Running Tests

Run all automated tests:

```bash
python -m pytest -v
```

Current test result: **15 tests passed**.

Tests cover API health, resource retrieval, availability filtering, invalid input, successful routing, repeated requests, capacity constraints, refrigerated trucks, hazmat validation, pickup distance, and daily driving-hour limits.

## Assumptions

- Supplied CSV files contain sample operational data.
- Average speed is assumed to be 40 km/h.
- An additional 30 minutes is included in trip time.
- Daily driving is limited to 9 hours.
- Pickup distance is measured from the assigned depot.
- SQLite is used for local persistence.

## Future Improvements

- Production database deployment.
- Distributed locking for multiple application workers.
- Real-road route optimization.
- Live GPS integration.
- Authentication and role-based access control.
- Improved monitoring and logging.
- Additional integration and edge-case tests.

## Author

Developed as part of the Furnishka Order Routing API technical assignment.
