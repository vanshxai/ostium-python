import os
import json
import hashlib
from eth_account import Account
from eth_account.hdaccount import generate_mnemonic,key_from_seed, seed_from_mnemonic
from web3 import Web3
from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes
from Crypto.Protocol.KDF import scrypt
import base64
import secrets

class KeyManager:
    def __init__(selF):
        self.account = None

    def create_wallet(self, password:str):
        """
        create a new wallt with private key, address and mnemonic
        """

        # generate entropy and create and mnemonic

#############################
# under process of making
#############################