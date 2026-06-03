"""Bulk-pull all hands for a batch of tritonpoker.plus episodes via the public GraphQL
API (no browser). Saves one JSON per episode to research/triton/episodes/<episodeId>.json.
ALL TOURNAMENT data (secondary tier) — see project notes. Resumable: skips episodes
whose output file already exists."""
import json, os, time, urllib.request, urllib.error

HERE = os.path.dirname(__file__)
OUT = os.path.join(HERE, "episodes")
os.makedirs(OUT, exist_ok=True)

ENDPOINT = "https://prod-public-serverless.triton-poker.com/graphql"
TOKEN = "ac2f7f11-3058-4cc3-8875-eeb28ba26f01"
EP_Q = ("query GetEpisode($episodeId: String!){ episode(episodeId:$episodeId){ "
        "episodeId title description indexedSegments{ handOffsets{ handId } } } }")
HAND_Q = (
 "query GetHand($handId: String!, $episodeId: String){ handV2(handId:$handId, episodeId:$episodeId){ __typename "
 "... on TexasHandV2 { handId orderNo dealerSeatNo noOfSeats startTimestamp endTimestamp "
 "blindLevel { bigBlind smallBlind ante } "
 "rounds { __typename "
 "... on PreFlop { name actions { ...A } } "
 "... on Flop { name communityCards actions { ...A } } "
 "... on Turn { name communityCard actions { ...A } } "
 "... on River { name communityCard actions { ...A } } } "
 "players { userId seatNo startChips endChips pocketCards user { nickname firstName lastName countryCode } } "
 "pots { totalAmount potPlayers { userId amount hasFolded } hi { totalAmount sidePlayers { userId amount hasFolded isWinner winAmount } } } } } } "
 "fragment A on PokerHandActionV2 { __typename "
 "... on SmallBlindActionV2 { userId amount type } ... on BigBlindActionV2 { userId amount type } "
 "... on AnteActionV2 { userId amount type } ... on StraddleActionV2 { userId amount type } "
 "... on RaiseActionV2 { userId amount type } ... on CallActionV2 { userId amount type } "
 "... on BetActionV2 { userId amount type } ... on AllInActionV2 { userId amount type } "
 "... on CheckActionV2 { userId type } ... on FoldActionV2 { userId type } }")

IDS = [
 "3b90a7a8-c0fe-424c-985c-ee01c80baf21","ba3c3cb9-5146-4d26-bc88-f60c0b7eb403",
 "130925de-7608-495e-81cf-392930c46ad0","6c11e21b-164d-4ffd-83d4-7b9ade306f0f",
 "50f00599-74fe-4f31-8b5b-6042b3ff8108","6fda106c-e19e-4caa-aa48-298515099360",
 "f26c8ea8-7c84-4f3e-9972-825ad8398d0f","407d05bb-25e0-44c1-bb69-81726de777aa",
 "8a849d52-dee2-4aba-beec-03466a4071f0","5105f7a1-1d4b-414c-a237-d5f1b11f2dbc",
 "1571d0be-347e-4abe-ae93-73f0b67cd6d5","1a5ccea1-5ac2-4605-9e48-502dd763de27",
 "ebf61f37-cab2-4d34-a460-db85c2d5fa34","ba49d3c2-1f10-4b72-a730-a96e4b401ff0",
 "78829365-1284-4c06-a886-036aa6bf36e2","0c54be44-18a2-40c5-98d4-c4ec4bb1d586",
 "cd0d0be6-eb81-4bd8-b20c-797ffe090521","1863a953-ebaf-4b13-8a99-87067681138c",
 "2b1e20fd-2c91-4ada-9d06-6b28d77a7fed","8bd3460d-d5f0-447a-a0bf-9a4b6ec1cf97",
 "94cda9bc-094a-4717-be0c-d65f1d6ccad9","0515e4df-70c2-485d-b152-ebdaf8aa8e7a",
 "a18c41b9-c6fa-4ba6-8dc7-fd437943103d","3d96b20c-446e-41cd-9d61-5b98d0a83348",
 "838c908f-a1d3-42f6-9766-b2e5e7b9a4de","de39e776-f156-4fff-91a8-6f9f39f015ad",
]

def gql(op, query, variables, tries=3):
    body = json.dumps({"operationName": op, "variables": variables, "query": query}).encode()
    for t in range(tries):
        try:
            req = urllib.request.Request(ENDPOINT, data=body, method="POST",
                headers={"content-type": "application/json", "nodelayaccesstoken": TOKEN, "accept": "*/*"})
            return json.load(urllib.request.urlopen(req, timeout=45))
        except (urllib.error.URLError, TimeoutError) as e:
            if t == tries - 1:
                raise
            time.sleep(1.0 + t)

grand = 0
for i, ep in enumerate(IDS, 1):
    out_path = os.path.join(OUT, f"{ep}.json")
    if os.path.exists(out_path):
        print(f"[{i}/26] skip {ep} (exists)", flush=True)
        continue
    try:
        ej = gql("GetEpisode", EP_Q, {"episodeId": ep})
        e = (ej.get("data") or {}).get("episode") or {}
        title = e.get("title"); desc = e.get("description")
        hids = []
        for s in e.get("indexedSegments") or []:
            for h in s.get("handOffsets") or []:
                if h["handId"] not in hids:
                    hids.append(h["handId"])
        hands = []
        for hid in hids:
            hj = gql("GetHand", HAND_Q, {"handId": hid, "episodeId": ep})
            hv = (hj.get("data") or {}).get("handV2")
            if hv and hv.get("__typename") == "TexasHandV2" and hv.get("handId"):
                hands.append(hv)
            time.sleep(0.03)
        hands.sort(key=lambda x: x.get("orderNo") or 0)
        json.dump({"episodeId": ep, "title": title, "description": desc, "hands": hands},
                  open(out_path, "w", encoding="utf-8"))
        grand += len(hands)
        print(f"[{i}/26] {ep}  {len(hands):>4} hands  | {title!r}", flush=True)
    except Exception as ex:
        print(f"[{i}/26] ERR {ep}: {ex}", flush=True)
print(f"DONE. grand total hands saved this run = {grand}", flush=True)
