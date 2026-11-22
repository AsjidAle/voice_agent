# Self-Hosted Non-Custodial Crypto Payment Gateway: Architecture & Implementation Plan

> **Executive Summary:**  
> This specification outlines a complete, self-hosted, non-custodial cryptocurrency payment gateway for Reyoz. It eliminates third-party payment processors (NOWPayments, Coinbase Commerce, BitPay), operates under a **zero-trust "Watch-Only" server model** where private keys **never** touch the Render web server or MongoDB, and prevents external observers from linking customer payments or viewing the merchant's aggregate revenue through **BIP-32/BIP-44 Hierarchical Deterministic (HD) address derivation**.

---

## Table of Contents
1. [Core Security Principles & Threat Model](#1-core-security-principles--threat-model)
2. [Wallet Creation & Private Key Provisioning](#2-wallet-creation--private-key-provisioning)
3. [Anti-Tracking & Address Unlinkability (HD Derivation)](#3-anti-tracking--address-unlinkability-hd-derivation)
4. [Supported Networks & Stablecoin Selection](#4-supported-networks--stablecoin-selection)
5. [Blockchain Monitoring & Transaction Verification](#5-blockchain-monitoring--transaction-verification)
6. [Treasury Management & Sweeping Strategies](#6-treasury-management--sweeping-strategies)
7. [Invoice Lifecycle & Edge Case Handling](#7-invoice-lifecycle--edge-case-handling)
8. [Data Models & MongoDB Schema](#8-data-models--mongodb-schema)
9. [Integration with Existing Reyoz Billing System](#9-integration-with-existing-reyoz-billing-system)
10. [Step-by-Step Implementation Roadmap](#10-step-by-step-implementation-roadmap)

---

## 1. Core Security Principles & Threat Model

### The "Watch-Only" (XPUB) Architecture
In a standard web deployment on platforms like Render or cloud virtual machines, storing private keys or wallet seed phrases in environment variables, application memory, or databases exposes the entire treasury to catastrophic loss if the server is compromised.

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                                COLD / AIR-GAPPED ENVIRONMENT                           │
│  (Owner's offline computer / Hardware Wallet / Password Manager)                       │
│                                                                                        │
│   BIP-39 Mnemonic Seed Phrase  ──►  Master Private Key (xprv)                          │
│                                            │                                           │
│                                            ▼                                           │
│                              Master Public Key (xpub)                                  │
└────────────────────────────────────────────┬───────────────────────────────────────────┘
                                             │  Export ONLY the xpub
                                             │  (One-time setup)
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                              REYOZ APPLICATION SERVER                                  │
│  (Render / FastAPI / MongoDB)                                                          │
│                                                                                        │
│  * Holds ONLY xpub                                                                     │
│  * Cannot spend funds                                                                  │
│  * Cannot sign transactions                                                            │
│  * Derives fresh deposit addresses: m/44'/60'/0'/0/{invoice_index}                     │
│  * Queries public RPC nodes / Indexers to detect incoming token transfers              │
│                                                                                        │
│  [THREAT MITIGATION]: Even if database, server, and logs are 100% breached,           │
│  the attacker obtains $0 because spending private keys do not exist on the server.     │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

### Threat Matrix & Mitigations

| Threat Vector | Attack Scenario | Architectural Defense |
|---|---|---|
| **Server Compromise / RCE** | Attacker breaches Render container or gains shell access. | **Zero Private Keys on Server.** Server only stores `xpub`. Attacker cannot initiate on-chain withdrawals or spend funds. |
| **Payer Balance Snooping** | A customer inspects the payment address on Etherscan/Tronscan to calculate total business revenue and customer volume. | **Unique HD Child Address Per Invoice.** Each invoice generates a fresh address with zero prior transaction history. Addresses are never reused. |
| **Address Clustering** | Blockchain surveillance firm links multiple customer addresses to the same merchant. | **Non-hardened child derivation at path `m/44'/.../0/i`** mathematically prevents reverse-deriving parent `xpub` from child public keys. Common-input-ownership clustering is avoided by avoiding un-mixed on-chain multi-input sweeps. |
| **Exchange Withdrawal Fee Shortage** | Customer sends $79 from Binance; Binance deducts $1 withdrawal fee; $78 arrives. | **Configurable Underpayment Tolerance.** Under small thresholds (e.g. 1% or $1.00), invoice is marked paid. Outside threshold, UI displays exact remaining balance on the same address. |
| **Double Spend / Mempool Replay** | Attacker broadcasts fake or unconfirmed transaction. | **Strict Confirmation Thresholds.** Subscriptions are only activated after transactions achieve finality block depth (e.g., 15 blocks on Base, 12 on Polygon, 19 on Tron). |

---

## 2. Wallet Creation & Private Key Provisioning

You requested a dedicated service to generate the wallet, protect the public/private keys, and send the keys separately to you (e.g., via email or an out-of-band channel) instead of storing them on Render.

### Critical Warning: The Plaintext Email Trap
> [!CAUTION]
> **Never transmit raw cryptocurrency private keys or seed phrases over standard SMTP email.**  
> Standard email is sent in plaintext across intermediate mail servers, indexed by email providers (Google, Microsoft), and stored permanently in inboxes. If an email account is breached, your entire crypto treasury can be drained instantly.

### Recommended Secure Delivery Workflows

We provide two production-grade options for provisioning:

#### Option A: Offline Local Keygen Tool (`scripts/crypto_wallet_keygen.py`) — Recommended
1. Run a lightweight, self-contained Python script on your personal computer (can even be disconnected from the internet):
   ```bash
   python3 scripts/crypto_wallet_keygen.py --network all
   ```
2. The script:
   - Uses cryptographically secure OS entropy (`os.urandom`) to generate a standard 12 or 24-word BIP-39 mnemonic seed phrase.
   - Derives the master private key (`xprv`) and master public key (`xpub`) for:
     - **EVM Chains** (Ethereum, Base, Polygon, Arbitrum, BSC): Derivation path `m/44'/60'/0'`
     - **Tron** (TRC-20 USDT): Derivation path `m/44'/195'/0'`
     - **Solana** (SPL USDC): Derivation path `m/44'/501'/0'`
   - Displays the 12/24 words in your terminal **once** for you to write down on paper, store in a password manager (1Password, Bitwarden), or import into a hardware wallet (Ledger, Trezor).
   - Outputs **only the public `xpub` strings**.
3. You paste the public `xpub` strings into the Reyoz Platform Admin (`/platform#/settings`) or Render environment variables.
4. **Security outcome:** The private keys never traverse the network and never touch any server.

#### Option B: In-Browser Air-Gapped WebCrypto Generator (Zero-Knowledge Web Portal)
If you prefer generating the wallet directly from the Reyoz Platform Admin UI:
1. Navigate to **Platform Admin → Crypto Gateway → Generate New Treasury Wallet**.
2. Client-side JavaScript (`window.crypto.subtle`) executes in your browser sandbox:
   - Generates the BIP-39 mnemonic phrase purely in browser RAM.
   - Prompts you to enter a local backup passphrase.
   - Encrypts the seed phrase client-side using **AES-256-GCM** derived with PBKDF2 (100,000 iterations).
   - Prompts you to download a password-protected `.enc` backup file or print an offline paper cold storage card.
3. The browser extracts the public `xpub` and posts **only the `xpub`** to `/api/platform/crypto/config`.
4. Browser RAM is wiped cleanly. The backend server never receives the private key.

#### Option C: Server-Side Ephemeral Generation with Encrypted One-Time Vault
If the server must generate the wallet programmatically:
1. The server generates the BIP-39 mnemonic in volatile memory.
2. The mnemonic is encrypted with a secret user passphrase provided in the request.
3. The server generates a one-time single-use retrieval token stored in memory with a 5-minute TTL.
4. The private key is purged from server RAM using `ctypes.memset`.
5. The owner accesses a one-time link, enters the passphrase, decrypts the mnemonic on their local device, and confirms safe receipt.
6. The database stores strictly the derived `xpub`.

---

## 3. Anti-Tracking & Address Unlinkability (HD Derivation)

### The Mathematics of Child Address Derivation (BIP-32 / BIP-44)
With Hierarchical Deterministic wallets, an Extended Public Key consists of:
$$\text{xpub} = (\text{chain\_code}, \text{public\_key})$$

Using non-hardened public derivation:
$$\text{Child Public Key}_i = \text{Parent Public Key} + \text{HMAC-SHA512}(\text{chain\_code}, \text{Parent Public Key} \parallel i)_{\text{left}} \times G$$

**Crucial Properties:**
1. **Public-to-Public Derivation:** Anyone with the `xpub` can compute $\text{Child Public Key}_i$ for any index $i \ge 0$ without knowing the parent private key.
2. **One-Way Unlinkability:** Given $\text{Child Public Key}_i$ and $\text{Child Public Key}_j$, an outside observer **cannot** determine if they share the same parent `xpub`.
3. **No Key Leakage:** Even if a payer discovers the private key of their individual deposit address (which they cannot, since only you hold the seed), non-hardened parent derivation cannot compromise sibling addresses unless the parent `xpub` is also compromised.

```
                     Master Extended Public Key (xpub)
                                    │
         ┌──────────────────────────┼──────────────────────────┐
         ▼                          ▼                          ▼
  Invoice #1001              Invoice #1002              Invoice #1003
  Path: .../0/1001           Path: .../0/1002           Path: .../0/1003
  Address: 0x7a3...          Address: 0x9b1...          Address: 0x2e4...
  Balance: $79.00            Balance: $79.00            Balance: $249.00
         │                          │                          │
         ▼                          ▼                          ▼
  Customer A sees ONLY       Customer B sees ONLY       Customer C sees ONLY
  their own 0x7a3...         their own 0x9b1...         their own 0x2e4...
  (Zero other txs)           (Zero other txs)           (Zero other txs)
```

### Sequence Index Management in MongoDB
To guarantee that no two invoices ever receive the same address, Reyoz uses an atomic sequence counter:
```python
# Atomic counter increment in MongoDB
res = db.counters.find_one_and_update(
    {"_id": "crypto_invoice_index"},
    {"$inc": {"seq": 1}},
    upsert=True,
    return_document=ReturnDocument.AFTER
)
invoice_index = res["seq"]
deposit_address = derive_address(xpub, invoice_index, network="base")
```

---

## 4. Supported Networks & Stablecoin Selection

To eliminate exchange rate volatility and avoid complex pricing fluctuation handling, the gateway will exclusively support **fiat-backed stablecoins (USDT & USDC)** on modern, low-fee networks.

### Recommended Launch Networks & Token Contracts

| Network | Token | Contract Address | Typical Gas Fee | Confirmation Time | Recommended Reason |
|---|---|---|---|---|---|
| **Base** | **USDC** | `0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913` | < $0.01 | ~2 seconds | Official Coinbase L2, zero friction for retail/US, lowest gas. |
| **Polygon PoS** | **USDT** | `0xc2132D05D31c914a87C6611C10748AEb04B58e8F` | < $0.02 | ~15 seconds | High global adoption, negligible gas fees. |
| **Polygon PoS** | **USDC** (Native) | `0x3c499c542cEF5E3811e1192ce70d8cC03d5c3359` | < $0.02 | ~15 seconds | Circle native USDC on Polygon. |
| **Arbitrum One** | **USDT** | `0xFd086bC7CD5C481DCC9C85ebE478A1C0b69FCbb9` | < $0.03 | ~3 seconds | High liquidity, prominent DeFi hub. |
| **Tron (TRC-20)** | **USDT** | `TR7NHqJEKQxGTCi8q8ZY4pL8otSzgjLj6t` | ~$1.00 | ~60 seconds | Dominant global commercial stablecoin rail (>50% market share). |
| **Ethereum Mainnet** | **USDT / USDC** | `0xdAC17F958D2ee523a2206206994597C13D831ec7` | $2.00 - $15.00+ | ~2.5 mins | Supported as optional; marked with *"Higher network fee"* warning in UI. |

> [!NOTE]
> All EVM networks (Ethereum, Base, Polygon, Arbitrum, BSC) use the **exact same address derivation algorithm** (`m/44'/60'/0'/0/i`). Therefore, one single EVM `xpub` allows your server to generate valid deposit addresses across Base, Polygon, Arbitrum, and Ethereum simultaneously!

---

## 5. Blockchain Monitoring & Transaction Verification

Instead of paying a third party for payment webhooks, Reyoz will monitor the blockchain directly using a **Hybrid Dual-Engine Architecture**:

```
                       ┌──────────────────────────────────────────────┐
                       │          BLOCKCHAIN DATA SOURCES             │
                       │  (Alchemy / QuickNode / Public RPCs / Tron)  │
                       └───────────────┬──────────────────────────────┘
                                       │
                    ┌──────────────────┴──────────────────┐
                    ▼                                     ▼
         [Push Stream / Webhook]               [Pull Background Poller]
       Alchemy Notify / QuickNode           FastAPI Scheduled Task (10s)
                    │                                     │
                    │  HTTP POST /webhook/crypto          │  eth_getLogs (JSON-RPC)
                    ▼                                     ▼
       ┌──────────────────────────────────────────────────────────────┐
       │                 REYOZ CRYPTO VERIFIER ENGINE                 │
       │                                                              │
       │  1. Match log: topic[0] == Transfer(address,address,uint256) │
       │  2. Match topic[2] (to) == invoice.deposit_address           │
       │  3. Verify contract address matches allowed token whitelist  │
       │  4. Decode value uint256 with proper token decimals (6 or 18)│
       │  5. Check block_number >= current_block - required_depth     │
       │  6. Transition invoice status: seen -> confirming -> paid    │
       │  7. Trigger app/billing/service.py: apply_event()            │
       └──────────────────────────────────────────────────────────────┘
```

### ERC-20 Transfer Log Parsing (Python Example)
On any EVM chain, an ERC-20 transfer emits the event:
$$\text{Transfer(address from, address to, uint256 value)}$$
- `topic[0]`: `0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef`
- `topic[1]`: 32-byte zero-padded sender address
- `topic[2]`: 32-byte zero-padded recipient address (`deposit_address`)
- `data`: 32-byte hex string representing the amount transferred.

The verifier simply runs:
```python
recipient = "0x" + log["topics"][2][-40:]
raw_amount = int(log["data"], 16)
token_amount = Decimal(raw_amount) / Decimal(10 ** token_decimals)
```

---

## 6. Treasury Management & Sweeping Strategies

Because each customer pays into a unique child address (`address_0`, `address_1`, `address_2`...), funds reside distributed across these addresses on-chain. How do you consolidate or spend these funds without putting your private keys on the server?

### Strategy 1: Watch-Only Multi-Account Local Wallet (Zero-Gas Aggregation) — Recommended
You do **not** need to sweep payments immediately!
1. Import your 12/24-word seed phrase into a multi-account wallet application on your personal computer or hardware device (e.g., **Rabby Wallet**, **Safe**, or **Sparrow/Electrum**).
2. Because the wallet knows the master seed, it automatically derives all child addresses (`m/44'/60'/0'/0/0` through `.../n`).
3. You can spend directly from any of these addresses or transfer them in chunks to an exchange or cold storage.
4. **Advantage:** No double-spending on gas fees.

### Strategy 2: Batch Sweeper Utility (`scripts/crypto_sweeper.py`)
When you want to consolidate balances from 20 or 50 customer deposit addresses into your main cold storage or exchange deposit address:
1. Run a local CLI script on your offline machine:
   ```bash
   python3 scripts/crypto_sweeper.py --network base --to 0xYourTreasuryAddress
   ```
2. The script queries the server API for all invoice addresses that hold a positive balance.
3. It signs and broadcasts transfer transactions locally during low-gas hours.
4. **Advantage:** Automated, clean accounting, bulk consolidation.

---

## 7. Invoice Lifecycle & Edge Case Handling

```
               ┌─────────────┐
               │    OPEN     │ (30-min timer, exchange rate locked)
               └──────┬──────┘
                      │
        ┌─────────────┴─────────────┐
        ▼                           ▼
 ┌──────────────┐            ┌──────────────┐
 │     SEEN     │            │   EXPIRED    │ (No payment seen in 30 min)
 │ (In mempool) │            └──────┬───────┘
 └──────┬───────┘                   │ Late tx arrives
        ▼                           ▼
 ┌──────────────┐            ┌──────────────┐
 │  CONFIRMING  │            │ RECOVERABLE  │ (Matched by unique address;
 │ (N/M blocks) │            │              │  credited or plan activated)
 └──────┬───────┘            └──────────────┘
        ▼
 ┌──────────────┐
 │     PAID     │ ──► Activate Subscription, Send Receipt, Referral Bonus
 └──────────────┘
```

### Handling Edge Cases

1. **Underpayment (Exchange withdrawal fee deducted):**
   - If difference $\le 1\%$ (or $\$1.00$): Mark as `paid` automatically. Absorb the nominal variance.
   - If difference $> 1\%$: Mark as `underpaid`. Display banner: *"Received 76.50 USDC of 79.00 USDC. Please send remaining 2.50 USDC to complete activation."*
2. **Overpayment:**
   - Mark invoice as `paid`. The excess balance is credited to the customer's account in `app/billing/credits.py` and deducted from their next renewal.
3. **Late Payment (Paid after 30-minute expiry):**
   - Because the address is permanently tied to that invoice in MongoDB, late funds are **never lost**.
   - If the fiat value has not dropped significantly, the invoice automatically switches to `paid`. If volatile, an alert appears in Platform Admin to approve or credit.
4. **Replay & Double Spending:**
   - Every transaction hash (`txid`) is recorded in the `billing_invoices` collection with a unique index. A transaction hash can never be counted twice.

---

## 8. Data Models & MongoDB Schema

### 1. `crypto_wallets` (Platform Configuration — Watch-Only)
```javascript
{
  "_id": "wallet_config",
  "active": true,
  "xpubs": {
    "evm": "xpub6Cc...[Master EVM Extended Public Key]",
    "tron": "xpub6Dd...[Master Tron Extended Public Key]"
  },
  "derivation_paths": {
    "evm": "m/44'/60'/0'/0",
    "tron": "m/44'/195'/0'/0"
  },
  "current_index": 142,           // Atomic counter for next address
  "tolerance_percent": 1.0,       // Auto-accept if underpaid by <= 1%
  "rate_lock_minutes": 30,
  "networks": {
    "base": { "enabled": true, "chain_id": 8453, "rpc": "https://mainnet.base.org", "confirmations": 15 },
    "polygon": { "enabled": true, "chain_id": 137, "rpc": "https://polygon-rpc.com", "confirmations": 12 },
    "arbitrum": { "enabled": true, "chain_id": 42161, "rpc": "https://arb1.arbitrum.io/rpc", "confirmations": 20 },
    "tron": { "enabled": true, "chain_id": 728126428, "rpc": "https://api.trongrid.io", "confirmations": 19 }
  },
  "tokens": [
    { "symbol": "USDC", "network": "base", "contract": "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913", "decimals": 6 },
    { "symbol": "USDT", "network": "polygon", "contract": "0xc2132D05D31c914a87C6611C10748AEb04B58e8F", "decimals": 6 },
    { "symbol": "USDT", "network": "tron", "contract": "TR7NHqJEKQxGTCi8q8ZY4pL8otSzgjLj6t", "decimals": 6 }
  ],
  "updated_at": ISODate("2026-11-22T04:00:00Z")
}
```

### 2. `billing_invoices` (Invoice & On-Chain Audit Record)
```javascript
{
  "_id": "inv_cr_8f29d10e",
  "tenant_id": "ten_harrogate_roofing",
  "provider": "crypto_self",
  "kind": "new",                  // new | renewal | upgrade
  "plan_id": "pro",
  "interval": "year",
  "amount_cents": 7900,           // £79.00 GBP
  "currency": "gbp",
  "crypto": {
    "network": "base",
    "token_symbol": "USDC",
    "token_contract": "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
    "derivation_index": 142,
    "deposit_address": "0x7a3F916b9945F31f415eFfAb9315A11e29B4d112",
    "target_amount_atomic": "99500000",   // 99.500000 USDC (based on GBP/USD rate)
    "target_amount_formatted": "99.50",
    "fx_rate_gbp_usd": 1.2595,
    "rate_locked_until": ISODate("2026-11-22T04:30:00Z"),
    "txid": "0x91d4e82b79412356c9a9...",
    "received_amount_atomic": "99500000",
    "confirmations": 18,
    "required_confirmations": 15,
    "block_number": 21894201
  },
  "status": "paid",               // open | seen | confirming | paid | underpaid | expired
  "paid_at": ISODate("2026-11-22T04:12:35Z"),
  "created_at": ISODate("2026-11-22T04:02:10Z"),
  "expires_at": ISODate("2026-11-22T04:32:10Z")
}
```

---

## 9. Integration with Existing Reyoz Billing System

The implementation plugs directly into the existing architecture in `app/billing/`:

1. **New Provider Class:**  
   [`app/billing/providers/crypto_self.py`](file:///Users/mac/workspace/voice-agent/app/billing/providers/crypto_self.py) inherits from `Provider`.
   - `create_checkout()` generates the `billing_invoices` record and derived address, returning the internal checkout URL `/pay/crypto/{invoice_id}`.
   - `change_plan()`, `cancel()`, `resume()` integrate with the tenant's manual renewal cycle.
2. **Provider Registry:**  
   Add `"crypto_self": crypto_self.CryptoSelf` to `registry()` in [`app/billing/providers/__init__.py`](file:///Users/mac/workspace/voice-agent/app/billing/providers/__init__.py#L109-L114).
3. **Checkout Screen in Plan & Billing (`static/admin/app.js`):**  
   - Next to *"Pay with Card"*, add *"Pay with Crypto (USDC / USDT)"*.
   - Renders a modal/screen with:
     - Token & Network selector (Base, Polygon, Tron, Arbitrum).
     - Live QR Code (formatted with standard `ethereum:0x...?contract=...` URI).
     - Copyable deposit address and amount.
     - Live 30-minute countdown timer.
     - Real-time status chip: *"Listening on blockchain..."* $\rightarrow$ *"Seen in mempool"* $\rightarrow$ *"Confirming (8/15)"* $\rightarrow$ *"Payment Complete!"*.
4. **Platform Admin Management (`static/platform/app.js`):**  
   - **Crypto Gateway tab**: View total crypto revenue, active invoice watchlist, derivation index, and RPC node health.
   - **Transaction Lookup**: Search any customer txid or address to instantly find the associated invoice and tenant.
   - **Manual overrides**: Ability to mark an invoice paid manually with an audit log note if a customer paid on the wrong network.

---

## 10. Step-by-Step Implementation Roadmap

```mermaid
flowchart TD
    P1["Phase 1: Keygen & Derivation Core"] --> P2["Phase 2: Database Schema & Invoices API"]
    P2 --> P3["Phase 3: Blockchain Watcher Engine"]
    P3 --> P4["Phase 4: Provider Adapter (crypto_self.py)"]
    P4 --> P5["Phase 5: Customer UI & Platform Admin"]
    P5 --> P6["Phase 6: Sweeper Tool & End-to-End Test"]
```

### Phase 1: Cryptographic Foundation & Local Keygen Tool
- [ ] Create `scripts/crypto_wallet_keygen.py`: Standalone CLI tool using `bip-utils` or `pycryptodome` to generate BIP-39 seed phrase and derive BIP-44 master `xpub` for EVM and Tron.
- [ ] Create `app/billing/crypto/derivation.py`: High-performance Python helper to derive child addresses `m/44'/60'/0'/0/i` from an `xpub` without any private keys.

### Phase 2: Database Schema & Invoices API
- [ ] Add `billing_invoices` collection and indexes:
  - `{"crypto.deposit_address": 1}` (unique)
  - `{"crypto.txid": 1}` (sparse, unique)
  - `{"status": 1, "expires_at": 1}`
- [ ] Create `app/api/crypto_billing.py` with endpoints:
  - `POST /api/billing/crypto/invoice`: Creates an invoice and reserves an address index.
  - `GET /api/billing/crypto/invoice/{id}`: Polls real-time invoice status.

### Phase 3: Blockchain Watcher Engine
- [ ] Create `app/billing/crypto/watcher.py`:
  - Implements lightweight async JSON-RPC client querying `eth_getLogs` for ERC-20 `Transfer` events matching active invoice addresses.
  - Adds TronGrid API query for Tron TRC-20 transfers.
  - Background loop running every 10–15 seconds on active (open/confirming) invoices.
- [ ] Optional: Add `/api/billing/webhook/crypto-rpc` endpoint for Alchemy/QuickNode webhook push alerts.

### Phase 4: Provider Adapter
- [ ] Create `app/billing/providers/crypto_self.py`: Implements the `Provider` interface.
- [ ] Connect `apply_event()` in `app/billing/service.py` to trigger on `payment.succeeded` when required block confirmations are verified.

### Phase 5: Frontend UI
- [ ] Update `static/admin/app.js`: Add *"Pay with Crypto"* button on Plan & Billing cards; build the QR code modal and websocket/polling live-status indicator.
- [ ] Update `static/platform/app.js`: Add Crypto Gateway settings (configure `xpub`, toggle networks, lookup transactions).

### Phase 6: Sweeper Tool & Testing
- [ ] Create `scripts/crypto_sweeper.py` for offline batch-consolidation of balances from child deposit addresses to the primary treasury wallet.
- [ ] Run testnet verification on Base Sepolia / Polygon Amoy testnets with mock USDC.
