"""Hält die Streamlit-App wach und weckt sie auf, falls sie bereits schläft.

Streamlit Community Cloud schickt Apps nach ca. 12 Stunden ohne Besuch in den
Ruhezustand. Dann zeigt die Seite nur noch "This app has gone to sleep" mit dem
Button "Yes, get this app back up!". Ein reiner Seitenaufruf weckt die App in
diesem Zustand NICHT auf, deshalb klickt dieses Skript den Button und wartet,
bis die App wirklich läuft.
"""

import sys
import time

from selenium import webdriver
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

APP_URL = "https://kqxntj5wiqk3w7s2zgk6dc.streamlit.app/"

# Text des Weck-Buttons auf der Schlaf-Seite von Streamlit Community Cloud
WAKE_BUTTON_XPATH = "//button[contains(., 'get this app back up')]"
# Die eigentliche App läuft in einem iframe; darin gibt es ein Element mit data-testid="stApp"
APP_IFRAME_CSS = "iframe[title='streamlitApp'], iframe[src*='/~/+/']"

PAGE_LOAD_WAIT = 20     # Sekunden, bis die Seite (Schlaf-Seite oder App) da ist
WAKE_UP_TIMEOUT = 180   # Sekunden, die das Aufwachen maximal dauern darf
STAY_ON_PAGE = 20       # Sekunden, die der Browser auf der laufenden App bleibt


def make_driver():
    chrome_options = Options()
    chrome_options.add_argument("--headless=new")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--window-size=1920,1080")
    chrome_options.add_argument("--disable-infobars")
    chrome_options.add_argument("--disable-extensions")
    return webdriver.Chrome(options=chrome_options)


def find_wake_button(driver):
    buttons = driver.find_elements(By.XPATH, WAKE_BUTTON_XPATH)
    return buttons[0] if buttons else None


def app_is_running(driver):
    """True, sobald im App-iframe das Streamlit-Grundgerüst geladen ist."""
    driver.switch_to.default_content()
    frames = driver.find_elements(By.CSS_SELECTOR, APP_IFRAME_CSS)
    if not frames:
        return False
    try:
        driver.switch_to.frame(frames[0])
        return bool(driver.find_elements(By.CSS_SELECTOR, "[data-testid='stApp']"))
    finally:
        driver.switch_to.default_content()


def wait_until(condition, timeout, interval=3):
    end = time.time() + timeout
    while time.time() < end:
        if condition():
            return True
        time.sleep(interval)
    return False


def visit_app():
    print("Starting headless Chrome...")
    driver = make_driver()

    try:
        print(f"Visiting: {APP_URL}")
        driver.get(APP_URL)

        # Warten, bis entweder die App oder die Schlaf-Seite zu sehen ist
        wait_until(lambda: app_is_running(driver) or find_wake_button(driver), PAGE_LOAD_WAIT)

        button = find_wake_button(driver)
        if button is not None:
            print("App schläft – klicke auf 'Yes, get this app back up!'")
            WebDriverWait(driver, 10).until(EC.element_to_be_clickable(button)).click()

            if not wait_until(lambda: app_is_running(driver), WAKE_UP_TIMEOUT, interval=5):
                print(f"FEHLER: App ist nach {WAKE_UP_TIMEOUT} s noch nicht aufgewacht.")
                return False
            print("App ist wieder wach.")
        elif app_is_running(driver):
            print("App läuft bereits.")
        else:
            print("FEHLER: Weder App noch Schlaf-Seite erkannt. Seitentitel:", driver.title)
            return False

        # Kurz auf der App bleiben, damit die WebSocket-Verbindung als Besuch zählt
        time.sleep(STAY_ON_PAGE)
        return True

    except TimeoutException as exc:
        print("FEHLER: Zeitüberschreitung:", exc)
        return False
    finally:
        driver.quit()
        print("Browser closed.")


if __name__ == "__main__":
    # Exit-Code != 0 lässt den GitHub-Actions-Lauf rot werden, damit Probleme auffallen
    sys.exit(0 if visit_app() else 1)
