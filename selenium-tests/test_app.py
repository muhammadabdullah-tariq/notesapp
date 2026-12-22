"""Selenium tests for the DevOps Notes App (extends the mid-term test_app.py).

BASE_URL    address of the running app (default http://localhost:8080)
HEADED=1    show the browser window while the tests run
CHROME_BIN  path to the browser, only needed if it is not found automatically
"""
import os
import time

import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

BASE_URL = os.environ.get("BASE_URL", "http://localhost:8080").rstrip("/")
PASSWORD = "password123"


@pytest.fixture
def driver():
    options = webdriver.ChromeOptions()
    if os.environ.get("HEADED") != "1":
        options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1280,900")
    if os.environ.get("CHROME_BIN"):
        options.binary_location = os.environ["CHROME_BIN"]
    browser = webdriver.Chrome(options=options)
    yield browser
    browser.quit()


def wait(driver):
    return WebDriverWait(driver, 20)


def fill(driver, **fields):
    for name, value in fields.items():
        driver.find_element(By.NAME, name).send_keys(value)


def register(driver):
    """Create a new account through the form. Returns its email."""
    email = f"selenium-{time.time_ns()}@example.com"
    driver.get(f"{BASE_URL}/register")
    wait(driver).until(EC.visibility_of_element_located((By.NAME, "name")))
    fill(driver, name="Selenium User", email=email, password=PASSWORD)
    driver.find_element(By.ID, "submit").click()
    wait(driver).until(EC.visibility_of_element_located((By.ID, "note")))
    return email


def test_homepage_loads(driver):
    driver.get(BASE_URL)
    title = wait(driver).until(EC.visibility_of_element_located((By.ID, "title")))
    assert title.text == "DevOps Notes App"


def test_frontend_reaches_backend_and_database(driver):
    driver.get(BASE_URL)
    wait(driver).until(EC.text_to_be_present_in_element((By.ID, "api-status"), "connected"))
    assert driver.find_element(By.ID, "api-status").text == "connected"
    assert driver.find_element(By.ID, "db-status").text == "connected"
    print("Served by:", driver.find_element(By.ID, "served-by").text)


def test_login_with_wrong_password_shows_error(driver):
    driver.get(f"{BASE_URL}/login")
    wait(driver).until(EC.visibility_of_element_located((By.NAME, "email")))
    fill(driver, email="nobody@example.com", password="wrong-password")
    driver.find_element(By.ID, "submit").click()
    error = wait(driver).until(EC.visibility_of_element_located((By.CLASS_NAME, "error")))
    assert error.text == "Invalid email or password"


def test_register_logout_and_login(driver):
    email = register(driver)
    assert driver.find_element(By.ID, "user-name").text == "Selenium User"
    driver.find_element(By.ID, "logout").click()
    wait(driver).until(EC.url_contains("/login"))
    fill(driver, email=email, password=PASSWORD)
    driver.find_element(By.ID, "submit").click()
    wait(driver).until(EC.url_contains("/notes"))


def test_add_note_and_delete_it(driver):
    register(driver)
    text = f"selenium test note {time.time_ns()}"
    driver.find_element(By.ID, "note").send_keys(text)
    driver.find_element(By.ID, "add").click()
    wait(driver).until(EC.text_to_be_present_in_element((By.ID, "notes"), text))

    # Reload: the note must come back from the database, not from browser memory.
    driver.refresh()
    wait(driver).until(EC.text_to_be_present_in_element((By.ID, "notes"), text))

    driver.find_element(By.CLASS_NAME, "delete").click()
    wait(driver).until(EC.alert_is_present()).accept()
    wait(driver).until(EC.text_to_be_present_in_element((By.ID, "count"), "0 notes"))
