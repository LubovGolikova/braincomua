from django.db import models
from django.contrib.postgres.fields import ArrayField


class Product(models.Model):
    # 1. Main data
    title = models.CharField(max_length=500, null=True)                # Full product title
    color = models.CharField(max_length=255, null=True)                # Color
    memory = models.CharField(max_length=255, null=True)               # Built-in memory
    manufacturer = models.CharField(max_length=255, null=True)         # Manufacturer / brand
    price = models.CharField(max_length=100, null=True)                # Regular price
    promo_price = models.CharField(max_length=100, null=True)          # Promo price (if exists)
    product_code = models.CharField(max_length=100, null=True)         # Product code
    reviews_count = models.CharField(max_length=100, null=True)        # Number of reviews
    screen_diagonal = models.CharField(max_length=255, null=True)      # Screen diagonal
    display_resolution = models.CharField(max_length=255, null=True)   # Display resolution

    # 2. Additional data
    images = ArrayField(models.CharField(max_length=1000, null=True), null=True, blank=True)  # Photo links
    characteristics = models.JSONField(null=True, blank=True)          # All characteristics as dict

    # 3. Service fields
    parser = models.CharField(max_length=50, null=True)                # Which parser collected the data
    link = models.URLField(max_length=1000, null=True)                 # Product page URL
    status = models.CharField(max_length=50, default="New", null=True) # Processing status: New -> Done

    def __str__(self):
        return self.title
