# -*- coding: utf-8 -*-
"""
Created on Sat Jul 18 13:01:02 2020

@author: OHyic
"""
#import selenium drivers
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException
from selenium.webdriver.chrome.service import Service

#import helper libraries
import time
import urllib.request
from urllib.parse import urlparse
import os
import requests
import io
from PIL import Image
import re

#custom patch libraries
import patch

class GoogleImageScraper():
    def __init__(self, webdriver_path, image_path, search_key="cat", number_of_images=1, headless=True, min_resolution=(0, 0), max_resolution=(1920, 1080), max_missed=10):
        #check parameter types
        image_path = os.path.join(image_path, search_key)
        if (type(number_of_images)!=int):
            print("[Error] Number of images must be integer value.")
            return
        if not os.path.exists(image_path):
            print("[INFO] Image path not found. Creating a new folder.")
            os.makedirs(image_path)
            
        #check if chromedriver is installed
        if (not os.path.isfile(webdriver_path)):
            is_patched = patch.download_lastest_chromedriver()
            if (not is_patched):
                exit("[ERR] Manual update required.")
        
        for i in range(2):
            try:
                #try going to www.google.com
                options = Options()
                # Stability Settings
                options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
                options.add_argument("--disable-blink-features=AutomationControlled")
                options.add_argument("--no-sandbox")
                options.add_argument("--disable-dev-shm-usage")
                options.add_argument("--disable-gpu")
                options.add_argument("--window-size=1920,1080")
                
                options.add_experimental_option("excludeSwitches", ["enable-automation"])
                options.add_experimental_option('useAutomationExtension', False)
                
                if(headless):
                    options.add_argument('--headless=new')

                print(f"[INFO] Initializing Chrome Driver using Selenium Manager...", flush=True)
                driver = webdriver.Chrome(options=options)
                
                # Further mask the automation
                driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
                    "source": """
                        Object.defineProperty(navigator, 'webdriver', {
                            get: () => false
                        })
                    """
                })
                
                driver.set_window_size(1400,1050)
                print("[INFO] Navigating to Google...", flush=True)
                driver.get("https://www.google.com")
                
                try:
                    # Optional: click "Reject all" if cookie banner appears
                    WebDriverWait(driver, 3).until(EC.element_to_be_clickable((By.ID, "W0wltc"))).click()
                except Exception:
                    pass
                
                break # Success! Exit the retry loop
            except Exception as e:
                print(f"[WARN] Connection failed: {e}", flush=True)
                #update chromedriver if version mismatch
                try:
                    pattern = r'(\d+\.\d+\.\d+\.\d+)'
                    versions = re.findall(pattern, str(e))
                    if versions:
                        version = versions[0]
                        print(f"[INFO] Attempting to patch chromedriver to version {version}", flush=True)
                        is_patched = patch.download_lastest_chromedriver(version)
                        if (not is_patched):
                             print("[ERR] Manual update required.", flush=True)
                    else:
                        print("[ERR] Unhandled browser error occurred.", flush=True)
                except Exception:
                    pass
                
                if i == 1: # If we've already retried, exit
                    exit("[ERR] Unable to initialize browser. Please check your Chrome installation.")

        self.driver = driver
        self.search_key = search_key
        self.number_of_images = number_of_images
        self.webdriver_path = webdriver_path
        self.image_path = image_path
        self.url = "https://www.google.com/search?q=%s&tbm=isch&udm=2"%(search_key)
        self.headless=headless
        self.min_resolution = min_resolution
        self.max_resolution = max_resolution
        self.max_missed = max_missed

    def find_image_urls(self):
        """
            This function search and return a list of image urls based on the search key.
        """
        print("[INFO] Gathering image links", flush=True)
        self.driver.get(self.url)
        image_urls=[]
        count = 0
        missed_count = 0
        while count < self.number_of_images and missed_count < self.max_missed:
            count_before = count
            try:
                # Scroll to load thumbnails
                self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                time.sleep(2)
                
                # Find all image thumbnails
                # div.F0uyec img is the modern container identified by the subagent
                thumbnails = self.driver.find_elements(By.CSS_SELECTOR, "div.F0uyec img")
                if not thumbnails:
                    thumbnails = self.driver.find_elements(By.CSS_SELECTOR, "img.Q4LuWd")
                if not thumbnails:
                    thumbnails = self.driver.find_elements(By.CSS_SELECTOR, "img.rg_i")
                
                print(f"[INFO] Found {len(thumbnails)} thumbnails", flush=True)
                
                for i in range(len(thumbnails)):
                    if count >= self.number_of_images:
                        break
                        
                    try:
                        # Skip early thumbnails
                        if i < count: 
                             continue

                        thumbnails[i].click()
                        time.sleep(1.5)
                        
                        # Better selectors for the actual image
                        selectors = ["img.sFlh5c.pT0Scc.iPVvYb", "img.n3VNCb", "img.iPVvYb"]
                        src = None
                        for selector in selectors:
                            elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                            for img in elements:
                                potential_src = img.get_attribute("src")
                                if potential_src and potential_src.startswith("http") and not "encrypted" in potential_src:
                                    src = potential_src
                                    break
                            if src: break
                            
                        if src and src not in image_urls:
                            print(f"[INFO] {self.search_key} \t #{count} \t {src}", flush=True)
                            image_urls.append(src)
                            count += 1
                        
                    except Exception:
                        continue
                        
                # Show more results if needed
                try:
                    show_more = self.driver.find_element(By.CSS_SELECTOR, ".mye4qd")
                    if show_more.is_displayed():
                        show_more.click()
                        time.sleep(2)
                except:
                    pass
                    
                if count == count_before:
                    missed_count += 1
                else:
                    missed_count = 0
                    
            except Exception as e:
                print(f"[ERROR] Error gathering links: {e}", flush=True)
                missed_count += 1
        
        self.driver.quit()
        print("[INFO] Google search ended", flush=True)
        return image_urls

    def save_images(self,image_urls, keep_filenames):
        print(keep_filenames)
        #save images into file directory
        """
            This function takes in an array of image urls and save it into the given image path/directory.
            Example:
                google_image_scraper = GoogleImageScraper("webdriver_path","image_path","search_key",number_of_photos)
                image_urls=["https://example_1.jpg","https://example_2.jpg"]
                google_image_scraper.save_images(image_urls)

        """
        print("[INFO] Saving image, please wait...")
        for indx,image_url in enumerate(image_urls):
            try:
                print("[INFO] Image url:%s"%(image_url))
                search_string = ''.join(e for e in self.search_key if e.isalnum())
                image = requests.get(image_url,timeout=5)
                if image.status_code == 200:
                    with Image.open(io.BytesIO(image.content)) as image_from_web:
                        try:
                            if (keep_filenames):
                                #extact filename without extension from URL
                                o = urlparse(image_url)
                                image_url = o.scheme + "://" + o.netloc + o.path
                                name = os.path.splitext(os.path.basename(image_url))[0]
                                #join filename and extension
                                filename = "%s.%s"%(name,image_from_web.format.lower())
                            else:
                                filename = "%s%s.%s"%(search_string,str(indx),image_from_web.format.lower())

                            image_path = os.path.join(self.image_path, filename)
                            print(
                                f"[INFO] {self.search_key} \t {indx} \t Image saved at: {image_path}")
                            image_from_web.save(image_path)
                        except OSError:
                            rgb_im = image_from_web.convert('RGB')
                            rgb_im.save(image_path)
                        image_resolution = image_from_web.size
                        if image_resolution != None:
                            if image_resolution[0]<self.min_resolution[0] or image_resolution[1]<self.min_resolution[1] or image_resolution[0]>self.max_resolution[0] or image_resolution[1]>self.max_resolution[1]:
                                image_from_web.close()
                                os.remove(image_path)

                        image_from_web.close()
            except Exception as e:
                print("[ERROR] Download failed: ",e)
                pass
        print("--------------------------------------------------")
        print("[INFO] Downloads completed. Please note that some photos were not downloaded as they were not in the correct format (e.g. jpg, jpeg, png)")
