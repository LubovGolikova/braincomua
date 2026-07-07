"""
Parses product info from a brain.com.ua product page (Apple iPhone 16 Pro Max)
using Requests + BeautifulSoup and saves the result to the database.
"""

import re
from pprint import pprint

import requests
from bs4 import BeautifulSoup

from load_django import *
from parser_app.models import Product

headers = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36',
    'Accept-Language': 'uk-UA,uk;q=0.9,en;q=0.8',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
    'Referer': 'https://www.google.com/',
    'Connection': 'keep-alive',
}

url = 'https://brain.com.ua/ukr/Mobilniy_telefon_Apple_iPhone_16_Pro_Max_256GB_Black_Titanium-p1145443.html'


def get_characteristic_value(container, label):
    """Finds a characteristic by its label and returns the text of the next span."""
    try:
        label_span = container.find('span', string=re.compile(label))
        value = label_span.find_next_sibling('span').get_text(' ', strip=True)
        return re.sub(r'\s+', ' ', value)
    except AttributeError:
        return None


r = requests.get(url, headers=headers)
soup = BeautifulSoup(r.text, 'html.parser')

product = {}

try:
    product['title'] = soup.find('h1', attrs={'class': 'main-title'}).text.strip()
except AttributeError:
    product['title'] = None

# characteristics block is used for several fields, so we find it once
characteristics_block = soup.find('div', attrs={'class': 'br-pr-chr'})

product['color'] = get_characteristic_value(characteristics_block, 'Колір')
product['memory'] = get_characteristic_value(characteristics_block, "Вбудована пам'ять")
product['manufacturer'] = get_characteristic_value(characteristics_block, 'Виробник')
product['screen_diagonal'] = get_characteristic_value(characteristics_block, 'Діагональ екрану')
product['display_resolution'] = get_characteristic_value(characteristics_block, 'Роздільна здатність')

# price block: br-pr-op is the old (regular) price shown only when a promo is active,
# br-pr-np is the current price (promo price if br-pr-op exists, regular price otherwise)
price_block = soup.find('div', attrs={'class': 'main-price-block'})

try:
    current_price = price_block.find('div', attrs={'class': 'br-pr-np'}).find('span').text.strip()
except AttributeError:
    current_price = None

try:
    old_price = price_block.find('div', attrs={'class': 'br-pr-op'}).find('span').text.strip()
except AttributeError:
    old_price = None

if old_price:
    product['price'] = old_price
    product['promo_price'] = current_price
else:
    product['price'] = current_price
    product['promo_price'] = None

try:
    slider = soup.find('div', attrs={'class': 'br-pr-slider'})
    product['images'] = [img.get('src') for img in slider.find_all('img', attrs={'class': 'br-main-img'})]
except AttributeError:
    product['images'] = None

try:
    code_text = soup.find('div', attrs={'class': 'product-code-num'}).text
    product['product_code'] = code_text.replace('Код товару:', '').strip()
except AttributeError:
    product['product_code'] = None

try:
    reviews_text = soup.find('a', attrs={'class': 'reviews-count'}).text
    product['reviews_count'] = re.search(r'\d+', reviews_text).group()
except AttributeError:
    product['reviews_count'] = None

try:
    characteristics = {}
    for item in characteristics_block.find_all('div', attrs={'class': 'br-pr-chr-item'}):
        for row in item.find_all('div', recursive=False):
            for pair in row.find_all('div', recursive=False):
                spans = pair.find_all('span', recursive=False)
                if len(spans) >= 2:
                    name = re.sub(r'\s+', ' ', spans[0].get_text(' ', strip=True))
                    value = re.sub(r'\s+', ' ', spans[1].get_text(' ', strip=True))
                    characteristics[name] = value
    product['characteristics'] = characteristics if characteristics else None
except AttributeError:
    product['characteristics'] = None

pprint(product)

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
    parser='bs4',
    link=url,
)
