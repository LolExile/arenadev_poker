"""Recon: list title/description/hand-count for a batch of tritonpoker.plus episodes
via the public GraphQL API (no browser). Tells us what the corpus is before bulk-pulling."""
import json, urllib.request, sys

ENDPOINT = "https://prod-public-serverless.triton-poker.com/graphql"
TOKEN = "ac2f7f11-3058-4cc3-8875-eeb28ba26f01"
EP_Q = ("query GetEpisode($episodeId: String!){ episode(episodeId:$episodeId){ "
        "episodeId title description indexedSegments{ handOffsets{ handId } } } }")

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

def gql(op, query, variables):
    body = json.dumps({"operationName": op, "variables": variables, "query": query}).encode()
    req = urllib.request.Request(ENDPOINT, data=body, method="POST",
        headers={"content-type": "application/json", "nodelayaccesstoken": TOKEN, "accept": "*/*"})
    return json.load(urllib.request.urlopen(req, timeout=40))

total = 0
print(f"{'#':>2} {'hands':>5}  title / description")
for i, ep in enumerate(IDS, 1):
    try:
        j = gql("GetEpisode", EP_Q, {"episodeId": ep})
        e = (j.get("data") or {}).get("episode") or {}
        hs = set()
        for s in e.get("indexedSegments") or []:
            for h in s.get("handOffsets") or []:
                hs.add(h["handId"])
        total += len(hs)
        print(f"{i:>2} {len(hs):>5}  {e.get('title')!r} | {(e.get('description') or '')[:85]}")
    except Exception as ex:
        print(f"{i:>2}  ERR  {ep} {ex}")
print(f"\nTOTAL episodes={len(IDS)}  total unique hands ~= {total}")
