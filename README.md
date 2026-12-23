# Contact Manager (ContactFlow)

A modern, responsive, full-stack **Contact Manager** web application built with **Python Flask**, **SQLite**, **HTML5**, **CSS3**, and **Vanilla JavaScript**.

## 1. Project Introduction
ContactFlow is a sleek SaaS-style contact management dashboard designed for storing, organizing, searching, categorizing, and managing personal and professional contacts with persistent SQLite storage.

## 2. Project Objectives
- Provide a clean, fast, and responsive interface for contact management.
- Implement full CRUD operations backed by SQLite with parameterized queries.
- Enforce server-side and client-side validation for Indian and international phone numbers and email addresses.
- Support CSV import/export, real-time search, favourites, category filtering, sorting, and light/dark themes.
- Ship with automated pytest tests, a production-ready `Dockerfile`, and a clean GitHub-ready structure.

## 3. Features
- **Dashboard & Live Statistics**: Dynamic counts for Total, Favourites, Family, Friends, College, and Work contacts.
- **Full CRUD**: Add, View, Edit, and Delete contacts with confirmation modals and toast notifications.
- **Real-Time Search & Filtering**: Live global search dropdown and on-page filtering by name, phone, email, company, or category.
- **Categories & Favourites**: Dedicated views for Family, Friends, College, Work, Other, and Favourites.
- **Sorting & View Modes**: Sort by A–Z, Z–A, Recently Added, or Oldest Added; switch between Card and Table layouts.
- **Validation & Duplicate Detection**: Supports 10-digit Indian mobile numbers (`+91` optional) and valid international formats, email format validation, and duplicate prevention.
- **Profile Avatars**: Optional safe image uploads (PNG/JPG/JPEG/GIF/WEBP, max 5 MB) with generated initials fallback.
- **CSV Export & Import**: One-click CSV export and validated CSV import with duplicate/error reporting.
- **Light & Dark Mode**: Persistent theme toggle stored in `localStorage`.
- **Responsive Design**: Collapsible sidebar, mobile drawer, and adaptive grid layouts.
- **Security**: CSRF token protection, parameterized SQL queries, safe filename handling, and graceful error pages.

## 4. Technology Stack
- **Backend**: Python 3.11, Flask 3.0, Jinja2, Gunicorn
- **Database**: SQLite 3
- **Frontend**: HTML5, CSS3, Vanilla JavaScript, Font Awesome 6, Google Fonts (Inter)
- **Testing**: pytest

## 5. Project Structure
```text
Mini_project/
├── app.py                  # Flask application factory, routes, validation & API
├── database.py             # SQLite schema initialization and parameterized queries
├── requirements.txt        # Python dependencies
├── Dockerfile              # Production container configuration
├── .dockerignore           # Files excluded from Docker build context
├── .gitignore              # Files excluded from Git
├── README.md               # Project documentation
├── instance/               # Local SQLite database directory (contacts.db)
├── uploads/                # Uploaded profile images directory
├── templates/
│   ├── base.html           # Shared layout, sidebar, topbar, modals
│   ├── dashboard.html      # Dashboard overview & statistics
│   ├── contacts.html       # All contacts / favourites (card & table views)
│   ├── category.html       # Category-filtered contact list
│   ├── contact_details.html# Detailed contact profile view
│   ├── settings.html       # Theme, CSV import/export, app info
│   └── error.html          # Custom 404 / 500 error page
├── static/
│   ├── css/style.css       # Modern SaaS light/dark styling & animations
│   └── js/app.js           # Theme, live search, AJAX favourites, modals, validation
└── tests/
    └── test_app.py         # Automated pytest suite
```

## 6. Database Schema (`contacts` table)
| Column | Type | Description |
| --- | --- | --- |
| `id` | `INTEGER PRIMARY KEY AUTOINCREMENT` | Unique contact ID |
| `full_name` | `TEXT NOT NULL` | Contact full name |
| `phone` | `TEXT NOT NULL` | Normalized phone number |
| `email` | `TEXT` | Email address |
| `category` | `TEXT` | Family, Friends, College, Work, Other |
| `address` | `TEXT` | Physical address |
| `company` | `TEXT` | Company or institution |
| `job_title` | `TEXT` | Role or title |
| `notes` | `TEXT` | Additional notes |
| `avatar` | `TEXT` | Uploaded avatar filename |
| `is_favourite` | `INTEGER DEFAULT 0` | `1` if favourite, `0` otherwise |
| `created_at` | `TIMESTAMP` | Creation timestamp |
| `updated_at` | `TIMESTAMP` | Last update timestamp |

## 7. Local Setup & Execution
```bash
# 1. Create and activate virtual environment (optional)
python -m venv .venv
.venv\Scripts\activate      # Windows
# source .venv/bin/activate # Linux/macOS

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the application
python app.py
```
Open `http://localhost:5000` in your browser.

## 8. API Endpoints
| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/` | Dashboard page |
| `GET` | `/contacts` | All contacts directory |
| `GET` | `/favourites` | Favourite contacts page |
| `GET` | `/contacts/<id>` | Contact details page |
| `GET` | `/contacts/category/<category>` | Filter by category |
| `POST` | `/contacts/add` | Add a new contact |
| `POST` | `/contacts/update/<id>` | Update an existing contact |
| `POST` | `/contacts/delete/<id>` | Delete a contact |
| `POST` | `/contacts/favourite/<id>` | Toggle favourite status |
| `GET` | `/api/contacts` | JSON list of contacts |
| `GET` | `/api/search?q=...` | JSON live search |
| `GET` | `/api/statistics` | JSON dashboard statistics |
| `GET` | `/contacts/export` | Download contacts CSV |
| `POST` | `/contacts/import` | Upload & import contacts CSV |

## 9. Testing
Run the automated test suite with pytest:
```bash
python -m pytest -v
```

## 10. Docker Instructions
*(Build and run manually when ready)*
```bash
docker build -t contact-manager:latest .
docker run -d -p 5000:5000 --name contact-manager \
  -v contact_data:/app/instance \
  -v contact_uploads:/app/uploads \
  contact-manager:latest
```

## 11. Application Screenshots
*(Add screenshots of your Dashboard, Contacts Grid, Table View, Dark Mode, and Contact Details here before submitting to GitHub.)*

## 12. Future Enhancements
- User authentication & multi-user workspaces.
- Contact tags and birthday reminders.
- vCard (`.vcf`) import/export support.

