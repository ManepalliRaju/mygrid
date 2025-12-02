import os
import time
import pyotp
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from dotenv import load_dotenv

load_dotenv()

USER_ID = os.getenv("ZERODHA_USER_ID")
PASSWORD = os.getenv("ZERODHA_PASSWORD")
TOTP_KEY = os.getenv("ZERODHA_TOTP_KEY")

def login_and_get_enctoken():
    """
    Automates the login process to Zerodha Kite and retrieves the enctoken.
    """
    if not USER_ID or not PASSWORD or not TOTP_KEY:
        raise Exception("Please set ZERODHA_USER_ID, ZERODHA_PASSWORD, and ZERODHA_TOTP_KEY in .env")

    print("Starting automated login...")
    
    # Setup Chrome options
    options = webdriver.ChromeOptions()
    options.add_argument("--headless") # Run in headless mode
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--window-size=1920,1080")
    
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    
    try:
        driver.get("https://kite.zerodha.com/")
        print("Opened Kite login page.")

        # Wait for User ID field and enter it
        wait = WebDriverWait(driver, 10)
        user_id_field = wait.until(EC.presence_of_element_located((By.ID, "userid")))
        user_id_field.send_keys(USER_ID)
        
        # Enter Password
        password_field = driver.find_element(By.ID, "password")
        password_field.send_keys(PASSWORD)
        
        # Click Login
        login_btn = driver.find_element(By.CSS_SELECTOR, "button[type='submit']")
        login_btn.click()
        print("Entered credentials.")

        # Wait for TOTP page
        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "h2.userid")))
        print("On 2FA page.")

        # Find TOTP input - it's type='number' and has placeholder '••••••'
        totp_input = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "input[type='number']")))
        
        # Generate TOTP
        totp = pyotp.TOTP(TOTP_KEY)
        token = totp.now()
        print(f"Generated TOTP: {token}")
        
        # Use JavaScript to set value and trigger events (Vue.js compatibility)
        totp_input.click()  # Focus first
        time.sleep(0.5)
        driver.execute_script(f"""
            arguments[0].value = '{token}';
            arguments[0].dispatchEvent(new Event('input', {{ bubbles: true }}));
            arguments[0].dispatchEvent(new Event('change', {{ bubbles: true }}));
        """, totp_input)
        time.sleep(0.5)
        
        # Click Continue
        try:
            continue_btn = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "button[type='submit']")))
            continue_btn.click()
            print("Clicked Continue.")
        except Exception as e:
            print(f"Could not click Continue: {e}")
            
        print("Entered TOTP.")

        # Wait for login to complete (check for dashboard or specific element)
        try:
            wait.until(EC.url_contains("kite.zerodha.com/dashboard"))
        except Exception:
            print(f"Timeout waiting for dashboard. Current URL: {driver.current_url}")
            try:
                error_msg = driver.find_element(By.CSS_SELECTOR, ".error").text
                print(f"Error message on page: {error_msg}")
            except:
                print("No specific error message found on page.")
            
            # Save page source
            with open("debug_page.html", "w", encoding="utf-8") as f:
                f.write(driver.page_source)
            print("Saved page source to debug_page.html")
            raise

        print("Login successful. Redirected to dashboard.")

        # Get cookies
        cookies = driver.get_cookies()
        enctoken = None
        for cookie in cookies:
            if cookie['name'] == 'enctoken':
                enctoken = cookie['value']
                break
        
        if enctoken:
            print("Successfully retrieved enctoken.")
            return enctoken
        else:
            raise Exception("Could not find enctoken in cookies.")

    except Exception as e:
        print(f"Login failed: {e}")
        # Save screenshot for debugging
        driver.save_screenshot("login_error.png")
        raise
    finally:
        driver.quit()

if __name__ == "__main__":
    try:
        token = login_and_get_enctoken()
        print(f"Enctoken: {token}")
    except Exception as e:
        print(e)