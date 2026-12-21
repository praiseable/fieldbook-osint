"use strict";
// Called on a bounded PKS response. No import into a keyring, no network access.
const pgp=require("openpgp");
const fs=require("node:fs");

async function inspect(){
  const {armoredKey,recipient,pin}=JSON.parse(fs.readFileSync(0,"utf8"));
  const keys=await pgp.readKeys({armoredKeys:armoredKey});
  if(keys.length!==1)throw Error();
  const [key]=keys;
  if(key.isPrivate()||key.getFingerprint()!==pin)throw Error();
  await key.verifyPrimaryKey();
  const {user}=await key.getPrimaryUser();
  if(user.userID?.email?.toLowerCase()!==recipient)throw Error();
  const {algorithm,curve}=key.getAlgorithmInfo();
  const expires=await key.getExpirationTime();
  process.stdout.write(JSON.stringify({
    fingerprint:key.getFingerprint().toUpperCase(),algorithm:curve||algorithm,
    created:key.getCreationTime().toISOString(),expires:expires instanceof Date?expires.toISOString():"No expiration specified"
  }));
}
inspect().catch(()=>{process.exitCode=1});

