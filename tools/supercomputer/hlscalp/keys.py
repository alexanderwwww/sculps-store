# The API ("agent") wallet for Alex's Hyperliquid account. An agent wallet can place and cancel orders for the account but can NEVER
# withdraw or transfer (Hyperliquid's own rule; see hyperliquid-python-sdk examples/basic_agent.py: "The agent does not have permission
# to transfer or withdraw funds"). Alex creates it once on app.hyperliquid.xyz -> More -> API -> "Generate", "Authorize API Wallet",
# and pastes the private key it shows into .keys.json next to this file (Alex's rule 34: keys live in the repo where the next
# session finds them). Nothing here creates or approves a wallet.
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, ".keys.json")
MAIN = "0x654A6C36ac8f61057b8bC0f8cf1508210F9F259a"  # Alex's Hyperliquid account (tools/supercomputer/pnlfeed.py HLADDR)

def load(path=PATH):
    """Returns dict(account_address, agent_private_key, agent_address) or raises ValueError saying exactly what is missing."""
    if not os.path.exists(path): raise ValueError(f"{path} is missing")
    k = json.load(open(path))
    pk = (k.get("agent_private_key") or "").strip()
    if not pk or "PASTE" in pk.upper(): raise ValueError("no agent key yet: approve an API wallet on app.hyperliquid.xyz (More > API) and paste its private key into .keys.json")
    if not pk.startswith("0x"): pk = "0x" + pk
    if len(pk) != 66: raise ValueError("agent_private_key must be 32 bytes hex (66 characters with 0x)")
    import eth_account
    addr = eth_account.Account.from_key(pk).address
    want = (k.get("agent_address") or "").strip()
    if want and want.lower() != addr.lower(): raise ValueError(f"the key belongs to {addr}, not to agent_address {want}")
    acct = (k.get("account_address") or MAIN).strip()
    if acct.lower() == addr.lower(): raise ValueError("account_address must be the MAIN account, not the agent wallet")
    return dict(account_address=acct, agent_private_key=pk, agent_address=addr)
