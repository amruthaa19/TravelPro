"""
data/generate_dataset.py
-------------------------
One-off generator script that builds a realistic travel_packages.csv
dataset with diverse, sensible destination/season/hotel/style/interest/
activity combinations (not random noise) so that content-based filtering
produces meaningful results.

Run directly to (re)generate the CSV:
    python data/generate_dataset.py
"""

import csv
import os
import random

random.seed(42)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_PATH = os.path.join(BASE_DIR, "travel_packages.csv")

# Each destination has a realistic profile: typical seasons, interests,
# activities, hotel tiers, and a budget range (in INR) per package.
DESTINATION_PROFILES = {
    "Goa": {
        "seasons": ["Winter", "Autumn"],
        "interests": ["Beach", "Nightlife", "Food", "Photography", "Adventure"],
        "activities": ["Beach Activities", "Scuba Diving", "City Tour", "Local Cuisine Tour", "Sightseeing"],
        "hotels": ["Budget", "Standard", "Premium", "Luxury"],
        "styles": ["Friends", "Couple", "Solo", "Family"],
        "budget": (12000, 60000),
    },
    "Manali": {
        "seasons": ["Summer", "Winter"],
        "interests": ["Adventure", "Nature", "Trekking", "Photography"],
        "activities": ["Trekking", "Camping", "Paragliding", "River Rafting", "Sightseeing"],
        "hotels": ["Budget", "Standard", "Premium"],
        "styles": ["Adventure", "Friends", "Couple", "Family"],
        "budget": (10000, 45000),
    },
    "Kashmir": {
        "seasons": ["Summer", "Spring", "Winter"],
        "interests": ["Nature", "Photography", "Culture", "Adventure"],
        "activities": ["Houseboat Stay", "Sightseeing", "Trekking", "Photography Walk"],
        "hotels": ["Standard", "Premium", "Luxury"],
        "styles": ["Couple", "Family", "Luxury", "Relaxation"],
        "budget": (25000, 90000),
    },
    "Kerala": {
        "seasons": ["Monsoon", "Autumn", "Winter"],
        "interests": ["Nature", "Culture", "Food", "Spiritual", "Wildlife"],
        "activities": ["Houseboat Stay", "Local Cuisine Tour", "Sightseeing", "Temple Visit", "Safari"],
        "hotels": ["Standard", "Premium", "Luxury"],
        "styles": ["Couple", "Family", "Relaxation", "Luxury"],
        "budget": (18000, 70000),
    },
    "Rajasthan": {
        "seasons": ["Winter", "Autumn"],
        "interests": ["Historical", "Culture", "Photography", "Shopping"],
        "activities": ["City Tour", "Sightseeing", "Shopping Tour", "Temple Visit", "Photography Walk"],
        "hotels": ["Standard", "Premium", "Luxury"],
        "styles": ["Family", "Couple", "Luxury", "Friends"],
        "budget": (20000, 85000),
    },
    "Ladakh": {
        "seasons": ["Summer"],
        "interests": ["Adventure", "Nature", "Photography", "Trekking"],
        "activities": ["Trekking", "Camping", "Sightseeing", "Photography Walk"],
        "hotels": ["Budget", "Standard", "Premium"],
        "styles": ["Adventure", "Solo", "Friends"],
        "budget": (22000, 65000),
    },
    "Ooty": {
        "seasons": ["Summer", "Winter"],
        "interests": ["Nature", "Photography", "Adventure"],
        "activities": ["Sightseeing", "Trekking", "City Tour", "Camping"],
        "hotels": ["Budget", "Standard", "Premium"],
        "styles": ["Family", "Couple", "Friends"],
        "budget": (9000, 35000),
    },
    "Munnar": {
        "seasons": ["Winter", "Monsoon", "Autumn"],
        "interests": ["Nature", "Adventure", "Photography", "Wildlife"],
        "activities": ["Trekking", "Sightseeing", "Camping", "Safari"],
        "hotels": ["Budget", "Standard", "Premium"],
        "styles": ["Couple", "Family", "Relaxation"],
        "budget": (10000, 40000),
    },
    "Jaipur": {
        "seasons": ["Winter", "Autumn"],
        "interests": ["Historical", "Culture", "Shopping", "Food"],
        "activities": ["City Tour", "Shopping Tour", "Sightseeing", "Temple Visit", "Local Cuisine Tour"],
        "hotels": ["Budget", "Standard", "Premium", "Luxury"],
        "styles": ["Family", "Friends", "Couple"],
        "budget": (8000, 40000),
    },
    "Udaipur": {
        "seasons": ["Winter", "Autumn", "Spring"],
        "interests": ["Historical", "Culture", "Photography"],
        "activities": ["City Tour", "Sightseeing", "Photography Walk", "Temple Visit"],
        "hotels": ["Standard", "Premium", "Luxury"],
        "styles": ["Couple", "Luxury", "Family"],
        "budget": (18000, 75000),
    },
    "Andaman": {
        "seasons": ["Winter", "Summer"],
        "interests": ["Beach", "Adventure", "Photography", "Wildlife"],
        "activities": ["Beach Activities", "Scuba Diving", "Sightseeing", "Camping"],
        "hotels": ["Standard", "Premium", "Luxury"],
        "styles": ["Couple", "Family", "Adventure", "Friends"],
        "budget": (30000, 95000),
    },
    "Coorg": {
        "seasons": ["Monsoon", "Winter", "Autumn"],
        "interests": ["Nature", "Adventure", "Food", "Wildlife"],
        "activities": ["Trekking", "Camping", "Local Cuisine Tour", "Sightseeing"],
        "hotels": ["Budget", "Standard", "Premium"],
        "styles": ["Couple", "Friends", "Relaxation"],
        "budget": (9000, 38000),
    },
    "Shimla": {
        "seasons": ["Summer", "Winter"],
        "interests": ["Nature", "Adventure", "Photography"],
        "activities": ["Sightseeing", "Trekking", "City Tour", "Camping"],
        "hotels": ["Budget", "Standard", "Premium"],
        "styles": ["Family", "Couple", "Friends"],
        "budget": (8000, 36000),
    },
    "Darjeeling": {
        "seasons": ["Spring", "Autumn", "Winter"],
        "interests": ["Nature", "Culture", "Photography"],
        "activities": ["Sightseeing", "Trekking", "City Tour", "Photography Walk"],
        "hotels": ["Budget", "Standard", "Premium"],
        "styles": ["Couple", "Family", "Friends"],
        "budget": (9000, 34000),
    },
    "Rishikesh": {
        "seasons": ["Summer", "Spring", "Autumn"],
        "interests": ["Adventure", "Spiritual", "Nature"],
        "activities": ["River Rafting", "Trekking", "Temple Visit", "Camping"],
        "hotels": ["Budget", "Standard", "Premium"],
        "styles": ["Adventure", "Solo", "Friends"],
        "budget": (6000, 28000),
    },
    "Pondicherry": {
        "seasons": ["Winter", "Autumn"],
        "interests": ["Beach", "Culture", "Food", "Photography"],
        "activities": ["Beach Activities", "City Tour", "Local Cuisine Tour", "Photography Walk"],
        "hotels": ["Budget", "Standard", "Premium"],
        "styles": ["Couple", "Solo", "Friends"],
        "budget": (8000, 32000),
    },
    "Hyderabad": {
        "seasons": ["Winter", "Autumn"],
        "interests": ["Historical", "Food", "Culture", "Shopping"],
        "activities": ["City Tour", "Local Cuisine Tour", "Sightseeing", "Shopping Tour"],
        "hotels": ["Budget", "Standard", "Premium", "Luxury"],
        "styles": ["Family", "Friends", "Couple"],
        "budget": (7000, 35000),
    },
    "Mumbai": {
        "seasons": ["Winter", "Autumn"],
        "interests": ["Culture", "Nightlife", "Food", "Shopping"],
        "activities": ["City Tour", "Shopping Tour", "Local Cuisine Tour", "Sightseeing"],
        "hotels": ["Standard", "Premium", "Luxury"],
        "styles": ["Friends", "Couple", "Family"],
        "budget": (10000, 55000),
    },
    "Delhi": {
        "seasons": ["Winter", "Autumn", "Spring"],
        "interests": ["Historical", "Culture", "Shopping", "Food"],
        "activities": ["City Tour", "Sightseeing", "Shopping Tour", "Local Cuisine Tour"],
        "hotels": ["Budget", "Standard", "Premium", "Luxury"],
        "styles": ["Family", "Friends", "Couple"],
        "budget": (7000, 42000),
    },
    "Agra": {
        "seasons": ["Winter", "Autumn"],
        "interests": ["Historical", "Culture", "Photography"],
        "activities": ["City Tour", "Sightseeing", "Photography Walk", "Temple Visit"],
        "hotels": ["Budget", "Standard", "Premium"],
        "styles": ["Family", "Couple", "Friends"],
        "budget": (6000, 30000),
    },
}

PACKAGE_NAME_TEMPLATES = [
    "{dest} {style} Getaway", "{dest} {interest} Special", "Explore {dest}",
    "{dest} {duration}-Day Escape", "Ultimate {dest} {style} Trip",
    "{dest} {interest} & {interest2} Tour", "Discover {dest}",
    "{dest} {hotel} Retreat", "{dest} Adventure Package",
    "Romantic {dest} Trip" ,"{dest} Family Vacation", "{dest} Weekend Trip",
]

DESCRIPTION_TEMPLATES = [
    "A {duration}-day {style_lower} trip to {dest} featuring {interest_lower} experiences "
    "including {act1_lower} and {act2_lower}, with {hotel_lower} accommodation.",
    "Enjoy {dest} on this {hotel_lower} package designed for {style_lower} travelers who love "
    "{interest_lower} and {interest2_lower}, with activities like {act1_lower}.",
    "This {duration}-day {dest} package blends {interest_lower} and {interest2_lower} through "
    "{act1_lower} and {act2_lower}, staying in {hotel_lower} hotels.",
    "Perfect for {style_lower} travelers, this {dest} itinerary covers {act1_lower}, "
    "{act2_lower}, and immersive {interest_lower} moments across {duration} days.",
]


def pick_two(items):
    items = list(items)
    random.shuffle(items)
    if len(items) >= 2:
        return items[0], items[1]
    return items[0], items[0]


def generate_packages(per_destination=15):
    rows = []
    pkg_id = 1
    for dest, profile in DESTINATION_PROFILES.items():
        for _ in range(per_destination):
            season = random.choice(profile["seasons"])
            hotel = random.choice(profile["hotels"])
            style = random.choice(profile["styles"])
            interests = random.sample(
                profile["interests"], k=min(len(profile["interests"]), random.choice([2, 2, 3]))
            )
            activities = random.sample(
                profile["activities"], k=min(len(profile["activities"]), random.choice([2, 3]))
            )
            duration = random.choice([3, 4, 5, 6, 7, 8, 10])
            low, high = profile["budget"]
            budget = round(random.randint(low, high) / 500) * 500
            rating = round(random.uniform(3.4, 4.9), 1)

            interest1, interest2 = pick_two(interests) if len(interests) >= 2 else (interests[0], interests[0])
            act1, act2 = pick_two(activities) if len(activities) >= 2 else (activities[0], activities[0])

            name_tpl = random.choice(PACKAGE_NAME_TEMPLATES)
            package_name = name_tpl.format(
                dest=dest, style=style, interest=interest1, interest2=interest2,
                duration=duration, hotel=hotel,
            )

            desc_tpl = random.choice(DESCRIPTION_TEMPLATES)
            description = desc_tpl.format(
                duration=duration, style_lower=style.lower(), dest=dest,
                interest_lower=interest1.lower(), interest2_lower=interest2.lower(),
                act1_lower=act1.lower(), act2_lower=act2.lower(), hotel_lower=hotel.lower(),
            )

            rows.append({
                "id": pkg_id,
                "package_name": package_name,
                "destination": dest,
                "budget": budget,
                "duration": duration,
                "season": season,
                "hotel": hotel,
                "travel_style": style,
                "interests": ", ".join(interests),
                "activities": ", ".join(activities),
                "rating": rating,
                "description": description,
            })
            pkg_id += 1
    return rows


def main():
    rows = generate_packages(per_destination=15)  # 20 destinations x 15 = 300 packages
    fieldnames = [
        "id", "package_name", "destination", "budget", "duration", "season",
        "hotel", "travel_style", "interests", "activities", "rating", "description",
    ]
    with open(OUT_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Generated {len(rows)} travel packages -> {OUT_PATH}")


if __name__ == "__main__":
    main()
