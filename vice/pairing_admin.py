"""Local-only administration of paired Android devices."""
import argparse
from . import database

def main():
    parser = argparse.ArgumentParser(description="List or revoke VICE paired devices.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="List paired devices and revocation state")
    revoke = sub.add_parser("revoke", help="Revoke one device ID")
    revoke.add_argument("device_id")
    args = parser.parse_args()
    database.initialize()
    if args.command == "list":
        devices = database.list_paired_devices()
        if not devices:
            print("No paired devices.")
        for item in devices:
            state = "REVOKED" if item["revoked_at"] else "ACTIVE"
            print(f"{state} | {item['device_id']} | {item['device_name']} | paired {item['created_at']} | last seen {item['last_seen_at'] or 'never'}")
    elif args.command == "revoke":
        if database.revoke_paired_device(args.device_id):
            print("Device revoked. Its token will no longer authenticate.")
        else:
            print("No active device matched that ID.")
if __name__ == "__main__":
    main()
