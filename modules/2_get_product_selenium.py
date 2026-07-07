"""
Opens brain.com.ua, searches for "Apple iPhone 15 128GB Black", opens the first
search result and parses product info using Selenium (XPath only).
Saves the result to the database.
"""

import os
import re
import time
from pprint import pprint

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException, TimeoutException

from load_django import *
from parser_app.models import Product

SEARCH_QUERY = 'Apple iPhone 15 128GB Black'


def get_characteristic_value(driver, label_xpath):
    """Finds a characteristic by its label XPath and returns the text of the next span."""
    try:
        value = driver.find_element(By.XPATH, label_xpath + '/following-sibling::span[1]')
        return re.sub(r'\s+', ' ', value.get_attribute('textContent').strip())
    except NoSuchElementException:
        return None


options = webdriver.ChromeOptions()
options.add_argument('--headless=new')
options.add_argument('--window-size=1440,1000')

# in Docker Selenium talks to a standalone Selenium Grid container,
# locally the env variable is absent and the installed Chrome is launched directly
remote_url = os.environ.get('SELENIUM_REMOTE_URL')
if remote_url:
    driver = webdriver.Remote(command_executor=remote_url, options=options)
else:
    driver = webdriver.Chrome(options=options)

product = {}

try:
    # Step 1: open the main page
    driver.get('https://brain.com.ua/')
    WebDriverWait(driver, 20).until(
        EC.presence_of_element_located((By.XPATH, "//input[@class='quick-search-input']"))
    )
    time.sleep(3)

    # Step 2: type the query into the visible search input
    search_input = [el for el in driver.find_elements(By.XPATH, "//input[@class='quick-search-input']") if el.is_displayed()][0]
    search_input.click()
    time.sleep(1)
    search_input.send_keys(SEARCH_QUERY)
    time.sleep(1)

    # Step 3: click the search button (typing opens an overlay with its own submit button)
    search_button = [el for el in driver.find_elements(By.XPATH, "//input[@class='qsr-submit']") if el.is_displayed()][0]
    search_button.click()
    WebDriverWait(driver, 20).until(
        EC.presence_of_element_located((By.XPATH, "//div[contains(@class,'br-pp-desc')]/a"))
    )
    time.sleep(3)

    # Step 4: click the first search result
    first_result = [el for el in driver.find_elements(By.XPATH, "//div[contains(@class,'br-pp-desc')]/a[contains(@href,'.html')]") if el.is_displayed()][0]
    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", first_result)
    time.sleep(1)
    first_result.click()
    WebDriverWait(driver, 20).until(
        EC.presence_of_element_located((By.XPATH, "//h1[@class='main-title']"))
    )
    time.sleep(3)

    product_url = driver.current_url

    # Step 5: collect product info
    try:
        product['title'] = driver.find_element(By.XPATH, "//h1[@class='main-title']").get_attribute('textContent').strip()
    except NoSuchElementException:
        product['title'] = None

    chr_block = "//div[@class='br-pr-chr']"
    product['color'] = get_characteristic_value(driver, chr_block + "//span[normalize-space(text())='Колір']")
    product['memory'] = get_characteristic_value(driver, chr_block + "//span[contains(text(),'Вбудована пам')]")
    product['manufacturer'] = get_characteristic_value(driver, chr_block + "//span[normalize-space(text())='Виробник']")
    product['screen_diagonal'] = get_characteristic_value(driver, chr_block + "//span[starts-with(normalize-space(text()),'Діагональ екрану')]")
    product['display_resolution'] = get_characteristic_value(driver, chr_block + "//span[starts-with(normalize-space(text()),'Роздільна здатність')]")

    # price block: br-pr-op is the old (regular) price shown only when a promo is active,
    # br-pr-np is the current price (promo price if br-pr-op exists, regular price otherwise)
    try:
        current_price = driver.find_element(
            By.XPATH, "//div[contains(@class,'main-price-block')]//div[@class='br-pr-np']//div[@class='price-wrapper']/span"
        ).get_attribute('textContent').strip()
    except NoSuchElementException:
        current_price = None

    try:
        old_price = driver.find_element(
            By.XPATH, "//div[contains(@class,'main-price-block')]//div[@class='br-pr-op']//div[@class='price-wrapper']/span"
        ).get_attribute('textContent').strip()
    except NoSuchElementException:
        old_price = None

    if old_price:
        product['price'] = old_price
        product['promo_price'] = current_price
    else:
        product['price'] = current_price
        product['promo_price'] = None

    try:
        images = driver.find_elements(By.XPATH, "//div[contains(@class,'br-pr-slider')]//img[@class='br-main-img']")
        product['images'] = [img.get_attribute('src') for img in images]
    except NoSuchElementException:
        product['images'] = None

    try:
        code_text = driver.find_element(By.XPATH, "//div[@class='product-code-num']").get_attribute('textContent')
        product['product_code'] = code_text.replace('Код товару:', '').strip()
    except NoSuchElementException:
        product['product_code'] = None

    try:
        reviews_text = driver.find_element(By.XPATH, "//a[contains(@class,'reviews-count')]").get_attribute('textContent')
        product['reviews_count'] = re.search(r'\d+', reviews_text).group()
    except (NoSuchElementException, AttributeError):
        product['reviews_count'] = None

    try:
        characteristics = {}
        rows = driver.find_elements(By.XPATH, chr_block + "//div[@class='br-pr-chr-item']/div/div")
        for row in rows:
            spans = row.find_elements(By.XPATH, './span')
            if len(spans) >= 2:
                name = re.sub(r'\s+', ' ', spans[0].get_attribute('textContent').strip())
                value = re.sub(r'\s+', ' ', spans[1].get_attribute('textContent').strip())
                characteristics[name] = value
        product['characteristics'] = characteristics if characteristics else None
    except NoSuchElementException:
        product['characteristics'] = None

    # Step 6: print collected data
    pprint(product)

    # Step 7: save to the database
    Product.objects.get_or_create(
        title=product['title'],
        color=product['color'],
        memory=product['memory'],
        manufacturer=product['manufacturer'],
        price=product['price'],
        promo_price=product['promo_price'],
        product_code=product['product_code'],
        reviews_count=product['reviews_count'],
        screen_diagonal=product['screen_diagonal'],
        display_resolution=product['display_resolution'],
        images=product['images'],
        characteristics=product['characteristics'],
        parser='selenium',
        link=product_url,
    )

except TimeoutException as error:
    print(f'Page did not load in time: {error}')
finally:
    driver.quit()
