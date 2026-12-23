import io
import os
import tempfile
import pytest

from app import create_app
import database as db


@pytest.fixture
def client():
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    upload_dir = tempfile.mkdtemp()

    app = create_app({
        "TESTING": True,
        "DATABASE_PATH": db_path,
        "UPLOAD_FOLDER": upload_dir,
        "CSRF_ENABLED": False,
    })

    with app.test_client() as client:
        yield client, app

    if os.path.exists(db_path):
        os.remove(db_path)


def test_app_startup_and_dashboard(client):
    c, _ = client
    res = c.get("/")
    assert res.status_code == 200
    assert b"Contact<span>Flow</span>" in res.data
    assert b"Total Contacts" in res.data


def test_add_contact_and_persistence(client):
    c, app = client
    res = c.post(
        "/contacts/add",
        json={
            "full_name": "Aarav Sharma",
            "phone": "9876543210",
            "email": "aarav@example.com",
            "category": "Work",
            "company": "TechCorp",
            "job_title": "Engineer",
            "is_favourite": True,
        },
        headers={"Accept": "application/json"},
    )
    assert res.status_code == 201
    data = res.get_json()
    assert data["ok"] is True
    assert data["contact"]["full_name"] == "Aarav Sharma"
    assert data["statistics"]["total"] == 1
    assert data["statistics"]["favourites"] == 1

    # Verify directly in SQLite
    rows = db.fetch_contacts(app.config["DATABASE_PATH"])
    assert len(rows) == 1
    assert rows[0]["email"] == "aarav@example.com"


def test_duplicate_contact_rejected(client):
    c, _ = client
    payload = {"full_name": "Priya Verma", "phone": "+919812345678", "email": "priya@example.com"}
    assert c.post("/contacts/add", json=payload).status_code == 201
    dup = c.post("/contacts/add", json={"full_name": "Priya 2", "phone": "+919812345678"})
    assert dup.status_code == 400
    assert "already exists" in dup.get_json()["error"].lower()


def test_view_contacts_and_details(client):
    c, _ = client
    created = c.post(
        "/contacts/add",
        json={"full_name": "Rohan Nair", "phone": "9123456789", "category": "Friends"},
    ).get_json()["contact"]

    res_list = c.get("/contacts")
    assert res_list.status_code == 200
    assert b"Rohan Nair" in res_list.data

    res_detail = c.get(f"/contacts/{created['id']}")
    assert res_detail.status_code == 200
    assert b"9123456789" in res_detail.data


def test_search_contacts_api(client):
    c, _ = client
    c.post("/contacts/add", json={"full_name": "Ananya Iyer", "phone": "9988776655", "company": "InnoLabs"})
    c.post("/contacts/add", json={"full_name": "Vikram Rao", "phone": "8877665544", "company": "Cloudify"})

    res = c.get("/api/search?q=InnoLabs")
    assert res.status_code == 200
    data = res.get_json()
    assert data["count"] == 1
    assert data["contacts"][0]["full_name"] == "Ananya Iyer"

    empty = c.get("/api/search?q=NoSuchPerson")
    assert empty.get_json()["count"] == 0


def test_edit_contact(client):
    c, _ = client
    created = c.post(
        "/contacts/add",
        json={"full_name": "Karan Mehta", "phone": "9000011111", "category": "College"},
    ).get_json()["contact"]

    res = c.post(
        f"/contacts/update/{created['id']}",
        json={
            "full_name": "Karan Mehta Updated",
            "phone": "9000011111",
            "email": "karan@newmail.com",
            "category": "Work",
            "notes": "Promoted",
        },
    )
    assert res.status_code == 200
    updated = res.get_json()["contact"]
    assert updated["full_name"] == "Karan Mehta Updated"
    assert updated["category"] == "Work"
    assert updated["notes"] == "Promoted"


def test_delete_contact(client):
    c, _ = client
    created = c.post(
        "/contacts/add",
        json={"full_name": "Meera Das", "phone": "9888877777"},
    ).get_json()["contact"]

    res = c.post(f"/contacts/delete/{created['id']}", headers={"Accept": "application/json"})
    assert res.status_code == 200
    assert res.get_json()["statistics"]["total"] == 0
    assert c.get(f"/contacts/{created['id']}").status_code == 404


def test_toggle_favourite(client):
    c, _ = client
    created = c.post(
        "/contacts/add",
        json={"full_name": "Sneha Roy", "phone": "9777766666"},
    ).get_json()["contact"]

    t1 = c.post(f"/contacts/favourite/{created['id']}", headers={"Accept": "application/json"}).get_json()
    assert t1["is_favourite"] is True
    assert t1["statistics"]["favourites"] == 1

    t2 = c.post(f"/contacts/favourite/{created['id']}", headers={"Accept": "application/json"}).get_json()
    assert t2["is_favourite"] is False
    assert t2["statistics"]["favourites"] == 0

    fav_page = c.get("/favourites")
    assert fav_page.status_code == 200


def test_category_filtering(client):
    c, _ = client
    c.post("/contacts/add", json={"full_name": "Mom", "phone": "9111122222", "category": "Family"})
    c.post("/contacts/add", json={"full_name": "Boss", "phone": "9333344444", "category": "Work"})

    res = c.get("/contacts/category/Family")
    assert res.status_code == 200
    assert b"Mom" in res.data
    assert b"Boss" not in res.data

    assert c.get("/contacts/category/UnknownCat").status_code == 404


def test_phone_validation(client):
    c, _ = client
    # Invalid short number
    assert c.post("/contacts/add", json={"full_name": "Bad One", "phone": "12345"}).status_code == 400
    # Invalid characters
    assert c.post("/contacts/add", json={"full_name": "Bad Two", "phone": "98abc54321"}).status_code == 400
    # Invalid Indian 10-digit starting with 1
    assert c.post("/contacts/add", json={"full_name": "Bad Three", "phone": "1234567890"}).status_code == 400
    # Valid +91 Indian number
    assert c.post("/contacts/add", json={"full_name": "Good IN", "phone": "+919876543211"}).status_code == 201
    # Valid international number
    assert c.post("/contacts/add", json={"full_name": "Good US", "phone": "+14155552671"}).status_code == 201


def test_email_validation(client):
    c, _ = client
    assert c.post("/contacts/add", json={"full_name": "Bad Email", "phone": "9876543212", "email": "not-an-email"}).status_code == 400
    assert c.post("/contacts/add", json={"full_name": "Bad Domain", "phone": "9876543213", "email": "a@b"}).status_code == 400
    assert c.post("/contacts/add", json={"full_name": "Good Email", "phone": "9876543214", "email": "valid@domain.com"}).status_code == 201


def test_csv_export_and_import(client):
    c, _ = client
    c.post("/contacts/add", json={"full_name": "Export User", "phone": "9555544444", "email": "exp@example.com", "category": "Work"})

    export_res = c.get("/contacts/export")
    assert export_res.status_code == 200
    assert "text/csv" in export_res.mimetype
    csv_text = export_res.data.decode("utf-8")
    assert "Export User" in csv_text

    import_payload = (
        "full_name,phone,email,category,company,job_title,address,notes,is_favourite\n"
        "Imported One,9666655555,imp1@example.com,Friends,Co,Dev,Addr,Hi,1\n"
        "Export User,9555544444,exp@example.com,Work,Co,Dev,Addr,Dup,0\n"
        "Invalid Row,abc,bad-email,Other,,,,,\n"
    )
    res_imp = c.post(
        "/contacts/import",
        data={"file": (io.BytesIO(import_payload.encode("utf-8")), "contacts.csv")},
        content_type="multipart/form-data",
        headers={"Accept": "application/json"},
    )
    assert res_imp.status_code == 200
    stats = res_imp.get_json()
    assert stats["imported"] == 1
    assert stats["failed"] == 2
    assert stats["duplicates"] == 1


def test_invalid_input_and_nonexistent_contact(client):
    c, _ = client
    assert c.post("/contacts/add", json={"full_name": "", "phone": ""}).status_code == 400
    assert c.get("/contacts/99999").status_code == 404
    assert c.post("/contacts/update/99999", json={"full_name": "Ghost", "phone": "9876543219"}).status_code == 404
    assert c.post("/contacts/delete/99999", headers={"Accept": "application/json"}).status_code == 404
    assert c.post("/contacts/favourite/99999", headers={"Accept": "application/json"}).status_code == 404


def test_api_contacts_and_statistics(client):
    c, _ = client
    c.post("/contacts/add", json={"full_name": "Stats Test", "phone": "9444433333", "category": "College"})
    res_stats = c.get("/api/statistics")
    assert res_stats.status_code == 200
    assert res_stats.get_json()["statistics"]["college"] == 1
    res_list = c.get("/api/contacts")
    assert res_list.status_code == 200
    assert res_list.get_json()["count"] == 1
