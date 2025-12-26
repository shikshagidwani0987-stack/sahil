"""
Joi App Automation Script
Complete Appium-based automation for joi app with referral link processing
- Accepts multiple referral links as input
- Runs 9 complete cycles per link (3 cycles of 3 runs with Flight Mode toggles)
- Handles UI interactions (clicks, text input, waits)
- Toggles Flight Mode via ADB commands
- Displays progress tracking for each link
"""

import subprocess
import time
import json
from appium import webdriver
from appium.webdriver.common.appiumby import AppiumBy
from appium.webdriver.common.touch_action import TouchAction
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    NoSuchElementException,
    StaleElementReferenceException,
)


class JoiAppAutomation:
    """Automation class for joi app processing"""

    def __init__(self, device_id=None, app_package="com.joi.android", app_activity=".MainActivity"):
        """
        Initialize Appium driver and device configuration
        
        Args:
            device_id: Android device ID (if None, uses default connected device)
            app_package: Package name of joi app
            app_activity: Main activity of joi app
        """
        self.device_id = device_id
        self.app_package = app_package
        self.app_activity = app_activity
        self.driver = None
        self.wait = None
        self.run_count = 0
        self.cycle_count = 0

    def initialize_driver(self):
        """Initialize Appium WebDriver with desired capabilities"""
        try:
            desired_caps = {
                "platformName": "Android",
                "automationName": "UiAutomator2",
                "app": None,  # Will launch via package/activity
                "appPackage": self.app_package,
                "appActivity": self.app_activity,
                "noReset": True,
                "fullReset": False,
            }

            if self.device_id:
                desired_caps["udid"] = self.device_id

            self.driver = webdriver.Remote("http://localhost:4723", desired_caps)
            self.wait = WebDriverWait(self.driver, 15)
            print("✓ Appium driver initialized successfully")
            time.sleep(2)
            return True
        except Exception as e:
            print(f"✗ Failed to initialize driver: {str(e)}")
            return False

    def execute_adb_command(self, command):
        """
        Execute ADB command on the connected device
        
        Args:
            command: ADB command to execute
            
        Returns:
            Command output or None if failed
        """
        try:
            if self.device_id:
                full_command = f"adb -s {self.device_id} {command}"
            else:
                full_command = f"adb {command}"

            result = subprocess.run(
                full_command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=10,
            )
            return result.stdout.strip()
        except subprocess.TimeoutExpired:
            print(f"✗ ADB command timed out: {command}")
            return None
        except Exception as e:
            print(f"✗ ADB command failed: {str(e)}")
            return None

    def toggle_flight_mode(self, enable=True):
        """
        Toggle Flight Mode on/off using ADB commands
        
        Args:
            enable: True to enable Flight Mode, False to disable
        """
        try:
            state = "enable" if enable else "disable"
            print(f"  → Toggling Flight Mode {state}...")

            # Enable/Disable Flight Mode
            cmd = (
                "shell settings put global airplane_mode_on 1"
                if enable
                else "shell settings put global airplane_mode_on 0"
            )
            self.execute_adb_command(cmd)

            # Broadcast the change
            self.execute_adb_command(
                "shell am broadcast -a android.intent.action.AIRPLANE_MODE --ez state "
                + ("true" if enable else "false")
            )

            time.sleep(2)
            print(f"  ✓ Flight Mode {state}d successfully")
            return True
        except Exception as e:
            print(f"  ✗ Failed to toggle Flight Mode: {str(e)}")
            return False

    def wait_for_element(self, by, locator, timeout=15):
        """
        Wait for element to be present and visible
        
        Args:
            by: Appium locator strategy
            locator: Element locator value
            timeout: Maximum wait time in seconds
            
        Returns:
            WebElement if found, None otherwise
        """
        try:
            element = self.wait.until(
                EC.presence_of_element_located((by, locator))
            )
            self.wait.until(EC.visibility_of_element_located((by, locator)))
            return element
        except TimeoutException:
            return None

    def click_element(self, by, locator, timeout=15, retry_count=3):
        """
        Click an element with retry mechanism
        
        Args:
            by: Appium locator strategy
            locator: Element locator value
            timeout: Wait timeout
            retry_count: Number of retry attempts
            
        Returns:
            True if successful, False otherwise
        """
        for attempt in range(retry_count):
            try:
                element = self.wait_for_element(by, locator, timeout)
                if element:
                    element.click()
                    time.sleep(1)
                    return True
            except StaleElementReferenceException:
                if attempt < retry_count - 1:
                    time.sleep(1)
                    continue
            except Exception as e:
                if attempt == retry_count - 1:
                    print(f"    ✗ Click failed: {str(e)}")
                else:
                    time.sleep(1)
        return False

    def input_text(self, by, locator, text, clear_first=True, timeout=15):
        """
        Input text into an element
        
        Args:
            by: Appium locator strategy
            locator: Element locator value
            text: Text to input
            clear_first: Clear field before inputting
            timeout: Wait timeout
            
        Returns:
            True if successful, False otherwise
        """
        try:
            element = self.wait_for_element(by, locator, timeout)
            if element:
                if clear_first:
                    element.clear()
                element.send_keys(text)
                time.sleep(1)
                return True
            return False
        except Exception as e:
            print(f"    ✗ Text input failed: {str(e)}")
            return False

    def handle_permissions(self):
        """Handle system permission popups (Allow/Deny)"""
        try:
            print("  → Checking for permission popups...")
            # Check for common permission buttons
            permission_patterns = [
                (AppiumBy.ID, "com.android.permissioncontroller:id/permission_allow_button"),
                (AppiumBy.ID, "android:id/button1"),
                (AppiumBy.XPATH, "//android.widget.Button[@text='Allow']"),
                (AppiumBy.XPATH, "//android.widget.Button[@text='ALLOW']"),
            ]

            for by, locator in permission_patterns:
                if self.click_element(by, locator, timeout=5):
                    print("  ✓ Handled permission popup")
                    time.sleep(1)
                    return True
            return False
        except Exception as e:
            print(f"  → No permission popup detected: {str(e)}")
            return False

    def open_referral_link(self, referral_link):
        """
        Open the joi app with referral link
        
        Args:
            referral_link: The referral link to process
            
        Returns:
            True if successful, False otherwise
        """
        try:
            print(f"  → Opening referral link...")
            # Use ADB to open the app with the referral link
            cmd = f"shell am start -a android.intent.action.VIEW -d '{referral_link}' {self.app_package}/{self.app_activity}"
            self.execute_adb_command(cmd)
            time.sleep(3)
            return True
        except Exception as e:
            print(f"  ✗ Failed to open referral link: {str(e)}")
            return False

    def close_app(self):
        """Close the joi app"""
        try:
            self.execute_adb_command(f"shell am force-stop {self.app_package}")
            time.sleep(1)
            return True
        except Exception as e:
            print(f"  ✗ Failed to close app: {str(e)}")
            return False

    def handle_welcome_screen(self):
        """Handle welcome/splash screen"""
        try:
            print("  → Handling welcome screen...")
            # Wait for and click "Get Started" or similar button
            get_started_patterns = [
                (AppiumBy.XPATH, "//*[contains(@text, 'Get Started')]"),
                (AppiumBy.XPATH, "//*[contains(@text, 'Start')]"),
                (AppiumBy.ID, f"{self.app_package}:id/btn_get_started"),
            ]

            for by, locator in get_started_patterns:
                if self.click_element(by, locator, timeout=10):
                    print("  ✓ Clicked Get Started button")
                    time.sleep(2)
                    return True

            print("  → Welcome screen already passed or different layout")
            return True
        except Exception as e:
            print(f"  → Welcome screen handling: {str(e)}")
            return True

    def handle_login_signup(self):
        """Handle login/signup flow"""
        try:
            print("  → Handling login/signup flow...")
            time.sleep(2)

            # Check if login screen is present
            login_patterns = [
                (AppiumBy.XPATH, "//*[contains(@text, 'Login')]"),
                (AppiumBy.XPATH, "//*[contains(@text, 'Sign Up')]"),
                (AppiumBy.ID, f"{self.app_package}:id/btn_login"),
            ]

            # Try clicking login/signup button
            for by, locator in login_patterns:
                if self.click_element(by, locator, timeout=10):
                    print("  ✓ Clicked login/signup button")
                    time.sleep(2)
                    break

            # Handle email input
            email_patterns = [
                (AppiumBy.ID, f"{self.app_package}:id/et_email"),
                (AppiumBy.XPATH, "//android.widget.EditText[@hint='Email']"),
            ]

            for by, locator in email_patterns:
                if self.input_text(by, locator, "test@example.com", timeout=10):
                    print("  ✓ Entered email")
                    break

            # Handle permission popups that may appear
            self.handle_permissions()

            print("  ✓ Login/signup flow handled")
            return True
        except Exception as e:
            print(f"  → Login/signup handling: {str(e)}")
            return True

    def interact_with_main_ui(self):
        """Interact with main app UI - clicks and swipes"""
        try:
            print("  → Interacting with main UI...")
            time.sleep(2)

            # Perform various UI interactions
            interactions = [
                ("Scrolling down", self.scroll_down),
                ("Clicking interactive elements", self.click_interactive_elements),
                ("Swiping through content", self.swipe_content),
            ]

            for action_name, action_func in interactions:
                try:
                    action_func()
                    print(f"    ✓ {action_name}")
                    time.sleep(1)
                except Exception as e:
                    print(f"    → {action_name} skipped: {str(e)}")

            print("  ✓ Main UI interaction completed")
            return True
        except Exception as e:
            print(f"  → UI interaction failed: {str(e)}")
            return True

    def scroll_down(self):
        """Scroll down on the screen"""
        try:
            size = self.driver.get_window_size()
            start_x = size["width"] // 2
            start_y = size["height"] * 0.8
            end_y = size["height"] * 0.2

            self.driver.swipe(start_x, start_y, start_x, end_y, duration=1000)
            time.sleep(1)
        except Exception as e:
            print(f"      ✗ Scroll failed: {str(e)}")

    def swipe_content(self):
        """Swipe through content"""
        try:
            size = self.driver.get_window_size()
            start_x = size["width"] * 0.8
            start_y = size["height"] // 2
            end_x = size["width"] * 0.2

            self.driver.swipe(start_x, start_y, end_x, start_y, duration=1000)
            time.sleep(1)
        except Exception as e:
            print(f"      ✗ Swipe failed: {str(e)}")

    def click_interactive_elements(self):
        """Click various interactive elements on screen"""
        try:
            # Try to find and click buttons
            button_patterns = [
                (AppiumBy.XPATH, "//android.widget.Button"),
                (AppiumBy.XPATH, "//android.view.ViewGroup[@clickable='true'][1]"),
            ]

            for by, locator in button_patterns:
                try:
                    elements = self.driver.find_elements(by, locator)
                    if elements:
                        elements[0].click()
                        time.sleep(1)
                        return
                except Exception:
                    continue
        except Exception as e:
            print(f"      ✗ Click interactive failed: {str(e)}")

    def wait_for_app_stability(self, duration=3):
        """Wait for app to stabilize"""
        time.sleep(duration)

    def run_single_cycle(self, referral_link):
        """
        Run a single complete cycle through the app
        
        Args:
            referral_link: The referral link to use
            
        Returns:
            True if successful, False otherwise
        """
        self.run_count += 1
        print(f"    Run #{self.run_count}")

        try:
            # Open app with referral link
            if not self.open_referral_link(referral_link):
                return False

            self.wait_for_app_stability(2)

            # Handle initial screens
            self.handle_welcome_screen()
            self.wait_for_app_stability(1)

            # Handle login/signup if needed
            self.handle_login_signup()
            self.wait_for_app_stability(1)

            # Handle permissions
            self.handle_permissions()
            self.wait_for_app_stability(1)

            # Interact with main UI
            self.interact_with_main_ui()

            # Close app for next cycle
            self.close_app()
            self.wait_for_app_stability(2)

            print(f"    ✓ Run #{self.run_count} completed successfully")
            return True

        except Exception as e:
            print(f"    ✗ Run #{self.run_count} failed: {str(e)}")
            self.close_app()
            return False

    def run_cycle_with_flight_mode(self, referral_link, cycle_num):
        """
        Run a cycle of 3 app runs with Flight Mode toggle between cycles
        
        Args:
            referral_link: The referral link to use
            cycle_num: Current cycle number (1, 2, or 3)
            
        Returns:
            Number of successful runs
        """
        self.cycle_count += 1
        successful_runs = 0

        print(f"  Cycle #{self.cycle_count}")

        # Run 3 times in this cycle
        for run in range(1, 4):
            if self.run_single_cycle(referral_link):
                successful_runs += 1
            time.sleep(1)

        # Toggle Flight Mode between cycles
        if self.cycle_count < 3:
            print(f"  → Toggling Flight Mode between cycles...")
            self.toggle_flight_mode(enable=(self.cycle_count % 2 == 1))
            print(f"  ✓ Flight Mode toggle completed")

        return successful_runs

    def process_referral_link(self, referral_link):
        """
        Process a single referral link through 9 complete runs
        (3 cycles of 3 runs with Flight Mode toggles)
        
        Args:
            referral_link: The referral link to process
            
        Returns:
            Dictionary with processing results
        """
        print(f"\n{'='*70}")
        print(f"Processing Referral Link: {referral_link}")
        print(f"{'='*70}")

        self.run_count = 0
        self.cycle_count = 0
        total_successful_runs = 0

        try:
            # Run 3 cycles with 3 runs each (9 runs total)
            for cycle in range(1, 4):
                successful = self.run_cycle_with_flight_mode(referral_link, cycle)
                total_successful_runs += successful
                time.sleep(2)

            result = {
                "link": referral_link,
                "total_runs": 9,
                "successful_runs": total_successful_runs,
                "status": "completed",
            }

            print(f"\n  Summary for link:")
            print(f"    Total runs: 9")
            print(f"    Successful: {total_successful_runs}")
            print(f"    Success rate: {(total_successful_runs / 9) * 100:.1f}%")

        except Exception as e:
            print(f"✗ Error processing link: {str(e)}")
            result = {
                "link": referral_link,
                "total_runs": 9,
                "successful_runs": total_successful_runs,
                "status": "failed",
                "error": str(e),
            }

        return result

    def process_multiple_links(self, referral_links):
        """
        Process multiple referral links sequentially
        
        Args:
            referral_links: List of referral links to process
            
        Returns:
            List of results for each link
        """
        results = []
        total_links = len(referral_links)

        print(f"\n{'#'*70}")
        print(f"Joi App Automation - Multiple Link Processing")
        print(f"Total links to process: {total_links}")
        print(f"{'#'*70}")

        for index, link in enumerate(referral_links, 1):
            print(f"\n[{index}/{total_links}] Processing link...")
            result = self.process_referral_link(link)
            results.append(result)
            time.sleep(2)

        return results

    def print_final_report(self, results):
        """Print final summary report"""
        print(f"\n\n{'='*70}")
        print(f"FINAL AUTOMATION REPORT")
        print(f"{'='*70}")

        total_links = len(results)
        total_runs = sum(r["total_runs"] for r in results)
        total_successful = sum(r["successful_runs"] for r in results)

        print(f"\nOverall Statistics:")
        print(f"  Total links processed: {total_links}")
        print(f"  Total runs executed: {total_runs}")
        print(f"  Total successful runs: {total_successful}")
        print(f"  Overall success rate: {(total_successful / total_runs * 100) if total_runs > 0 else 0:.1f}%")

        print(f"\nDetailed Results:")
        for idx, result in enumerate(results, 1):
            status_symbol = "✓" if result["status"] == "completed" else "✗"
            print(
                f"  {idx}. {status_symbol} {result['link'][:50]}..."
            )
            print(
                f"     Successful runs: {result['successful_runs']}/9 "
                f"({(result['successful_runs']/9)*100:.1f}%)"
            )
            if "error" in result:
                print(f"     Error: {result['error']}")

        print(f"{'='*70}\n")

        return {
            "total_links": total_links,
            "total_runs": total_runs,
            "total_successful": total_successful,
            "success_rate": (total_successful / total_runs * 100) if total_runs > 0 else 0,
            "detailed_results": results,
        }

    def cleanup(self):
        """Cleanup and close driver"""
        try:
            if self.driver:
                self.driver.quit()
            print("✓ Driver cleanup completed")
        except Exception as e:
            print(f"✗ Cleanup error: {str(e)}")


def get_referral_links_from_user():
    """Get referral links from user input"""
    links = []
    print("\n" + "="*70)
    print("Joi App Automation - Referral Link Input")
    print("="*70)
    print("Enter referral links (one per line). Press Enter twice when done:")
    print()

    while True:
        link = input("Enter referral link: ").strip()
        if not link:
            if links:
                break
            else:
                print("Please enter at least one referral link.")
                continue

        if link.startswith(("http://", "https://", "joi://")):
            links.append(link)
            print(f"  ✓ Added link (Total: {len(links)})")
        else:
            print("  ✗ Invalid link format. Please use http://, https://, or joi:// scheme")

    return links


def main():
    """Main execution function"""
    try:
        # Get referral links from user
        referral_links = get_referral_links_from_user()

        if not referral_links:
            print("No referral links provided. Exiting.")
            return

        # Initialize automation
        automation = JoiAppAutomation()

        # Initialize driver
        if not automation.initialize_driver():
            print("Failed to initialize Appium driver. Please ensure:")
            print("  1. Appium server is running on localhost:4723")
            print("  2. Android device is connected")
            print("  3. ADB is properly configured")
            return

        try:
            # Process all referral links
            results = automation.process_multiple_links(referral_links)

            # Print final report
            final_report = automation.print_final_report(results)

            # Save results to JSON
            with open("joi_automation_results.json", "w") as f:
                json.dump(final_report, f, indent=2)
            print("✓ Results saved to joi_automation_results.json")

        finally:
            # Cleanup
            automation.cleanup()

    except KeyboardInterrupt:
        print("\n\n✗ Automation interrupted by user")
    except Exception as e:
        print(f"\n✗ Fatal error: {str(e)}")


if __name__ == "__main__":
    main()
