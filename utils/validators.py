"""
utils/validators.py
--------------------
Reusable validation helpers for authentication forms and preference forms.
Kept independent from the UI layer so they can be unit-tested and reused
by future phases (e.g. admin forms).
"""

import re

EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")


def is_non_empty(value: str) -> bool:
    return value is not None and str(value).strip() != ""


def is_valid_email(email: str) -> bool:
    if not is_non_empty(email):
        return False
    return bool(EMAIL_REGEX.match(email.strip()))


def is_valid_username(username: str) -> tuple[bool, str]:
    if not is_non_empty(username):
        return False, "Username is required."
    username = username.strip()
    if len(username) < 3:
        return False, "Username must be at least 3 characters."
    if len(username) > 30:
        return False, "Username must be under 30 characters."
    if not re.match(r"^[A-Za-z0-9_]+$", username):
        return False, "Username can only contain letters, numbers, and underscores."
    return True, ""


def check_password_strength(password: str) -> tuple[bool, str]:
    """Basic password-strength validation."""
    if not is_non_empty(password):
        return False, "Password is required."
    if len(password) < 6:
        return False, "Password must be at least 6 characters."
    has_letter = any(c.isalpha() for c in password)
    has_digit = any(c.isdigit() for c in password)
    if not (has_letter and has_digit):
        return False, "Password should contain both letters and numbers."
    return True, ""


def passwords_match(password: str, confirm_password: str) -> bool:
    return password == confirm_password


def is_valid_budget(value: str) -> tuple[bool, str]:
    if not is_non_empty(value):
        return False, "Budget is required."
    try:
        amount = float(value)
    except ValueError:
        return False, "Budget must be a number."
    if amount <= 0:
        return False, "Budget must be greater than 0."
    if amount > 10_000_000:
        return False, "Budget value seems unrealistic."
    return True, ""


def is_valid_duration(value: str) -> tuple[bool, str]:
    if not is_non_empty(value):
        return False, "Duration is required."
    try:
        days = int(value)
    except ValueError:
        return False, "Duration must be a whole number of days."
    if days <= 0 or days > 60:
        return False, "Duration must be between 1 and 60 days."
    return True, ""


def validate_registration_form(full_name, username, email, password, confirm_password):
    """Runs the full set of registration validations, returns (is_valid, error_message)."""
    if not is_non_empty(full_name):
        return False, "Full name is required."

    ok, msg = is_valid_username(username)
    if not ok:
        return False, msg

    if not is_valid_email(email):
        return False, "Please enter a valid email address."

    ok, msg = check_password_strength(password)
    if not ok:
        return False, msg

    if not passwords_match(password, confirm_password):
        return False, "Passwords do not match."

    return True, ""


def validate_login_form(username, password):
    if not is_non_empty(username) or not is_non_empty(password):
        return False, "Username and password are required."
    return True, ""


def validate_preferences_form(destination, budget, duration, season,
                               hotel_preference, travel_style, interests, activities):
    if not is_non_empty(destination):
        return False, "Please select a destination."

    ok, msg = is_valid_budget(budget)
    if not ok:
        return False, msg

    ok, msg = is_valid_duration(duration)
    if not ok:
        return False, msg

    if not is_non_empty(season):
        return False, "Please select a season."
    if not is_non_empty(hotel_preference):
        return False, "Please select a hotel preference."
    if not is_non_empty(travel_style):
        return False, "Please select a travel style."
    if not interests:
        return False, "Please select at least one interest."
    if not activities:
        return False, "Please select at least one activity."

    return True, ""


def validate_package_form(name, destination, budget, duration, season, hotel,
                          travel_style, rating, interests, activities, description):
    """Validates the admin package form. Returns (errors: list, cleaned: dict)."""
    errors = []
    if not is_non_empty(name):
        errors.append("Package name is required.")
    if not is_non_empty(destination):
        errors.append("Destination is required.")
    ok, msg = is_valid_budget(str(budget))
    if not ok:
        errors.append(msg)
    ok, msg = is_valid_duration(str(duration))
    if not ok:
        errors.append(msg)
    try:
        rating_val = float(rating)
        if not (0 <= rating_val <= 5):
            raise ValueError
    except (TypeError, ValueError):
        errors.append("Rating must be a number between 0 and 5.")
        rating_val = None
    for label, val in (("Season", season), ("Hotel", hotel), ("Travel style", travel_style)):
        if not is_non_empty(val):
            errors.append(f"{label} is required.")
    if errors:
        return errors, {}
    return [], {
        "package_name": name.strip(), "destination": destination.strip(),
        "budget": float(str(budget).replace(",", "")), "duration": int(float(duration)),
        "season": season.strip(), "hotel": hotel.strip(), "travel_style": travel_style.strip(),
        "interests": interests.strip(), "activities": activities.strip(),
        "rating": rating_val, "description": (description or "").strip(),
    }
