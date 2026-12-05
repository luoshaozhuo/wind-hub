=== License tool acceptance summary ===
- Protocol equivalence vs upstream LiscenceUtil (server/liscense/.../LiscenceUtil.java, RsaUtil.java, G.java):
  machine_code = RSA_pub(gen_ms|DC-EMS|board), license = RSA_pub(gen_ms|DC-EMS|board|expiry_ms)
  Cipher("RSA") = RSA/ECB/PKCS1Padding == openssl rsa_padding_mode:pkcs1
  MILLIS_PER_YEAR 86400_000*365 == 31536000000 in gen-license.sh; default years 20; SYSCODE=DC-EMS
- Admin private key = upstream LiscenceUtil embedded keypair (present in dc-ems.jar LiscenceUtil.class;
  key material NOT missing -> not BLOCKED). Extracted PEM kept OUTSIDE repo at /tmp only for test run.
- 24/24 functional checks PASS (see 10_genlicense_functional.txt): normal path, format, expiry window,
  semantic source|expiry append, negative cases (bad base64/non-RSA/wrong product/malformed/empty board/
  wrong key/missing key/loose perms/years bounds 0,-1,101,abc,1000) and accept years 1,100.
- liscense-1.0.jar absent from release tree; jar fat-merged license classes; gen-license.sh invokes no Java.
- Remaining for Task 7: end-to-end install + verify against the real DCEMS service (checkLisence),
  including expired-license rejection.
