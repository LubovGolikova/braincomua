"""
Opens brain.com.ua, searches for "Apple iPhone 15 128GB Black", opens the first
search result and parses product info using Playwright (XPath only).
Saves the result to the database.
"""

import os
import re
import time
from pprint import pprint

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout

from load_django import *
from parser_app.models import Product

SEARCH_QUERY = 'Apple iPhone 15 128GB Black'


def get_characteristic_value(page, label_xpath):
    """Finds a characteristic by its label XPath and returns the text of the next span."""
    element = page.query_selector('xpath=' + label_xpath + '/following-sibling::span[1]')
    if element is None:
        return None
    return re.sub(r'\s+', ' ', element.text_content().strip())


product = {}
product_url = None

# Chromium inside a Docker container runs as root and requires --no-sandbox
browser_args = ['--no-sandbox'] if os.environ.get('IN_DOCKER') else []

with sync_playwright() as playwright:
    browser = playwright.chromium.launch(headless=True, args=browser_args)
    page = browser.new_page(viewport={'width': 1440, 'height': 1000})

    try:
        # Step 1: open the main page
        page.goto('https://brain.com.ua/', timeout=60000)
        page.wait_for_selector("xpath=//input[@class='quick-search-input']", state='attached', timeout=20000)
        time.sleep(3)

        # Step 2: type the query into the visible search input
        search_input = [el for el in page.query_selector_all("xpath=//input[@class='quick-search-input']") if el.is_visible()][0]
        search_input.click()
        time.sleep(1)
        search_input.fill(SEARCH_QUERY)
        time.sleep(1)

        # Step 3: click the search button (typing opens an overlay with its own submit button)
        search_button = [el for el in page.query_selector_all("xpath=//input[@class='qsr-submit']") if el.is_visible()][0]
        search_button.click()
        page.wait_for_selector("xpath=//div[contains(@class,'br-pp-desc')]/a", timeout=20000)
        time.sleep(3)

        # Step 4: click the first search result
        first_result = [el for el in page.query_selector_all("xpath=//div[contains(@class,'br-pp-desc')]/a[contains(@href,'.html')]") if el.is_visible()][0]
        first_result.scroll_into_view_if_needed()
        time.sleep(1)
        first_result.click()
        page.wait_for_selector("xpath=//h1[@class='main-title']", state='attached', timeout=20000)
        time.sleep(3)

        product_url = page.url

        # Step 5: collect product info
        title_element = page.query_selector("xpath=//h1[@class='main-title']")
        product['title'] = title_element.text_content().strip() if title_element else None

        chr_block = "//div[@class='br-pr-chr']"
        product['color'] = get_characteristic_value(page, chr_block + "//span[normalize-space(text())='Колір']")
        product['memory'] = get_characteristic_value(page, chr_block + "//span[contains(text(),'Вбудована пам')]")
        product['manufacturer'] = get_characteristic_value(page, chr_block + "//span[normalize-space(text())='Виробник']")
        product['screen_diagonal'] = get_characteristic_value(page, chr_block + "//span[starts-with(normalize-space(text()),'Діагональ екрану')]")
        product['display_resolution'] = get_characteristic_value(page, chr_block + "//span[starts-with(normalize-space(text()),'Роздільна здатність')]")

        # price block: br-pr-op is the old (regular) price shown only when a promo is active,
        # br-pr-np is the current price (promo price if br-pr-op exists, regular price otherwise)
        current_price_element = page.query_selector(
            "xpath=//div[contains(@class,'main-price-block')]//div[@class='br-pr-np']//div[@class='price-wrapper']/span"
        )
        current_price = current_price_element.text_content().strip() if current_price_element else None

        old_price_element = page.query_selector(
            "xpath=//div[contains(@class,'main-price-block')]//div[@class='br-pr-op']//div[@class='price-wrapper']/span"
        )
        old_price = old_price_element.text_content().strip() if old_price_element else None

        if old_price:
            product['price'] = old_price
            product['promo_price'] = current_price
        else:
            product['price'] = current_price
            product['promo_price'] = None

        images = page.query_selector_all("xpath=//div[contains(@class,'br-pr-slider')]//img[@class='br-main-img']")
        product['images'] = [img.get_attribute('src') for img in images] if images else None

        code_element = page.query_selector("xpath=//div[@class='product-code-num']")
        product['product_code'] = code_element.text_content().replace('Код товару:', '').strip() if code_element else None

        try:
            reviews_element = page.query_selector("xpath=//a[contains(@class,'reviews-count')]")
            product['reviews_count'] = re.search(r'\d+', reviews_element.text_content()).group()
        except AttributeError:
            product['reviews_count'] = None

        characteristics = {}
        for row in page.query_selector_all('xpath=' + chr_block + "//div[@class='br-pr-chr-item']/div/div"):
            spans = row.query_selector_all('xpath=./span')
            if len(spans) >= 2:
                name = re.sub(r'\s+', ' ', spans[0].text_content().strip())
                value = re.sub(r'\s+', ' ', spans[1].text_content().strip())
                characteristics[name] = value
        product['characteristics'] = characteristics if characteristics else None

        # Step 6: print collected data
        pprint(product)

    except PlaywrightTimeout as error:
        print(f'Page did not load in time: {error}')
    finally:
        browser.close()

# Step 7: save to the database
# (done outside the sync_playwright block, because the Django ORM refuses
# to run inside the event loop that Playwright keeps in this thread)
if product:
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
        parser='playwright',
        link=product_url,
    )
