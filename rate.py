from db.supabase_client import get_client


def main() -> None:
    client = get_client()

    # Fetch the 15 most recent instant/digest items
    resp = (
        client.table("items")
        .select("id, title, source, score, category, one_line_takeaway, status")
        .in_("status", ["instant", "digest"])
        .order("created_at", desc=True)
        .limit(15)
        .execute()
    )
    items = resp.data or []
    if not items:
        print("No instant/digest items found in Supabase yet.")
        return

    # Skip items you already rated
    rated_resp = client.table("feedback").select("item_id").execute()
    rated_ids = {row["item_id"] for row in (rated_resp.data or [])}
    unrated = [item for item in items if item["id"] not in rated_ids]

    if not unrated:
        print("All recent delivered items are already rated.")
        return

    print(f"\nFound {len(unrated)} unrated item(s). Keys: [u] Useful | [n] Noise | [s] Skip | [q] Quit\n")

    for item in unrated:
        print("-" * 64)
        print(f"[{item['score']}/10 | {item['source']} | {item.get('category', 'general')}]")
        print(f"Title: {item['title']}")
        if item.get("one_line_takeaway"):
            print(f"Takeaway: {item['one_line_takeaway']}")

        choice = input("Vote (u/n/s/q): ").strip().lower()
        if choice == "q":
            break
        if choice == "u":
            client.table("feedback").insert({"item_id": item["id"], "vote": "useful"}).execute()
            print("  -> Saved as USEFUL")
        elif choice == "n":
            client.table("feedback").insert({"item_id": item["id"], "vote": "noise"}).execute()
            print("  -> Saved as NOISE")
        else:
            print("  -> Skipped")

    print("\nDone. Your next run of main.py will use these votes to calibrate Gemini.")


if __name__ == "__main__":
    main()