#!/usr/bin/env python3
"""
Simple TOTP Generator for Zerodha 2FA
Generates 6-digit TOTP code from your TOTP secret key
"""

import pyotp
import os
from dotenv import load_dotenv
import time

def generate_totp():
    """Generate TOTP code from .env file"""
    
    # Load environment variables
    load_dotenv()
    
    totp_key = os.getenv('ZERODHA_TOTP_KEY')
    
    if not totp_key:
        print("❌ ERROR: ZERODHA_TOTP_KEY not found in .env file")
        print("\nPlease add your TOTP key to .env file:")
        print("ZERODHA_TOTP_KEY=YOUR_TOTP_SECRET_KEY")
        return None
    
    if totp_key == 'YOUR_TOTP_KEY':
        print("❌ ERROR: Please replace 'YOUR_TOTP_KEY' with your actual TOTP secret key in .env file")
        return None
    
    # Generate TOTP
    totp = pyotp.TOTP(totp_key)
    code = totp.now()
    
    # Get time remaining for this code
    remaining = 30 - (int(time.time()) % 30)
    
    return code, remaining

def main():
    """Main function to display TOTP"""
    print("\n" + "="*50)
    print("  ZERODHA TOTP GENERATOR")
    print("="*50)
    
    result = generate_totp()
    
    if result:
        code, remaining = result
        print(f"\n  [TOTP Code]: {code}")
        print(f"  [Valid for]: {remaining} seconds")
        print("\n" + "="*50)
        print("\n>> Use this code for Zerodha 2FA login\n")
    else:
        print("\n" + "="*50 + "\n")

if __name__ == "__main__":
    main()
