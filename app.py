from flask import Flask, render_template, request
from web3 import Web3
import hashlib
import json
import requests

app = Flask(__name__)

# ---------- CONFIG ----------
INFURA_URL = "https://sepolia.infura.io/v3/a2668c03b31d4ac19cdc38fcfeeef007"
CONTRACT_ADDRESS = "0x0e020201BAa293FeC60270D51012B5fF4d365239"
PRIVATE_KEY = "975a208b7811a3f554dd5baad76d3987f2270a3c10e6771cd2353001566c8192"
PINATA_JWT = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VySW5mb3JtYXRpb24iOnsiaWQiOiJmNjFiZmVkMC1mNzUzLTQwMWYtYjhhZi00ZDJhZGExYTNiNWQiLCJlbWFpbCI6Imxva2VzaC5idXJ1Z3VwYWxsaUBzYXNpLmFjLmluIiwiZW1haWxfdmVyaWZpZWQiOnRydWUsInBpbl9wb2xpY3kiOnsicmVnaW9ucyI6W3siZGVzaXJlZFJlcGxpY2F0aW9uQ291bnQiOjEsImlkIjoiRlJBMSJ9LHsiZGVzaXJlZFJlcGxpY2F0aW9uQ291bnQiOjEsImlkIjoiTllDMSJ9XSwidmVyc2lvbiI6MX0sIm1mYV9lbmFibGVkIjpmYWxzZSwic3RhdHVzIjoiQUNUSVZFIn0sImF1dGhlbnRpY2F0aW9uVHlwZSI6InNjb3BlZEtleSIsInNjb3BlZEtleUtleSI6IjE3NzkwMzJhNmU4ZDgyMjg3ZmQ0Iiwic2NvcGVkS2V5U2VjcmV0IjoiNTYyZTQ2Njk4N2NkNTAzMDU2ZWU4MGI5OGEwMGEwZTQ1ZjMyYzBhMGZkMWUzYjBjNjA5MDlkNzk2NzIwYTRjZSIsImV4cCI6MTgwMjMzMTMzNn0.E9B2yRTEjfjgF89nUOYS-fEpqpLpkeOd-8YszPfejrE"
# ---------------------------

w3 = Web3(Web3.HTTPProvider(INFURA_URL))

with open("abi.json") as f:
    abi = json.load(f)

contract = w3.eth.contract(address=CONTRACT_ADDRESS, abi=abi)
account = w3.eth.account.from_key(PRIVATE_KEY)

# ---------- UTILITIES ----------

def hash_pdf(file_bytes):
    return hashlib.sha256(file_bytes).hexdigest()

def upload_to_ipfs(file_bytes, filename):
    url = "https://api.pinata.cloud/pinning/pinFileToIPFS"

    headers = {
        "Authorization": f"Bearer {PINATA_JWT}"
    }

    files = {
        "file": (filename, file_bytes)
    }

    r = requests.post(url, files=files, headers=headers)

    data = r.json()
    print("PINATA RESPONSE:", data)   # IMPORTANT DEBUG LINE

    if "IpfsHash" not in data:
        raise Exception(f"Pinata error: {data}")

    return "ipfs://" + data["IpfsHash"]


def store_on_chain(cert_hash, ipfs_link):
    nonce = w3.eth.get_transaction_count(account.address)

    tx = contract.functions.store_certificate(
        cert_hash, ipfs_link
    ).build_transaction({
        "chainId": 11155111,
        "gas": 200000,
        "nonce": nonce,
    })

    signed = w3.eth.account.sign_transaction(tx, PRIVATE_KEY)
    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    return w3.to_hex(tx_hash)

# ---------- ROUTES ----------

@app.route("/")
def home():
    return """
    <h2>Blockchain Certificate System</h2>
    <a href="/issue">Issue Certificate</a><br>
    <a href="/verify">Verify Certificate</a>
    """

@app.route("/issue", methods=["GET", "POST"])
def issue():
    if request.method == "POST":
        pdf = request.files["certificate"]

        file_bytes = pdf.read()
        cert_hash = hash_pdf(file_bytes)
        ipfs_link = upload_to_ipfs(file_bytes, pdf.filename)
        tx_hash = store_on_chain(cert_hash, ipfs_link)

        return f"""
        <h3>Certificate Issued</h3>
        <p><b>Hash:</b> {cert_hash}</p>
        <p><b>IPFS:</b> {ipfs_link}</p>
        <p><b>Tx:</b> {tx_hash}</p>
        <a href="/issue">Back</a>
        """

    return render_template("issue.html")

@app.route("/verify", methods=["GET", "POST"])
def verify():
    if request.method == "POST":
        pdf = request.files["certificate"]
        file_bytes = pdf.read()
        cert_hash = hash_pdf(file_bytes)

        exists, ipfs_link = contract.functions.verify_certificate(
            cert_hash
        ).call()

        if exists:
            return f"""
            <h3>VERIFIED</h3>
            <p>Hash: {cert_hash}</p>
            <p>IPFS: {ipfs_link}</p>
            <a href="/verify">Back</a>
            """
        else:
            return f"""
            <h3>NOT VERIFIED</h3>
            <p>Hash: {cert_hash}</p>
            <a href="/verify">Back</a>
            """

    return render_template("verify.html")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
