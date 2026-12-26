//+------------------------------------------------------------------+
//|                                      AFTS_IFC07_Parity_Test.mq5  |
//|     AFTS Phase 2 — On-Terminal Strict READ-ONLY Parity Script    |
//|                                                                  |
//| Exercises AFTS_IFC07_ReadOnly.mqh directly inside MetaTrader 5:  |
//|   - Safety invariants (all execution flags strictly false)       |
//|   - Frame encoding/decoding vectors (FRAME-01..FRAME-04)         |
//|   - 17-message READ-ONLY allowlist acceptance                    |
//|   - 12 forbidden mutating command rejections                     |
//|   - Constant-time equality helper                                |
//|                                                                  |
//| Zero trade execution calls. Zero sockets. Zero account mutation. |
//| Note: NOT compiled in Linux container. MetaEditor compilation    |
//| and execution on Windows MT5 remain REQUIRED for GB-W06/GB-W07.  |
//+------------------------------------------------------------------+
#property copyright "AFTS"
#property version   "2.00"
#property strict
#property script_show_confirm

#include <AFTS_IFC07_ReadOnly.mqh>

int g_passCount = 0;
int g_failCount = 0;

void AssertTrue(const string name, const bool cond, const string detail)
{
   if(cond)
   {
      g_passCount++;
      Print("[PASS] ", name, " :: ", detail);
   }
   else
   {
      g_failCount++;
      Print("[FAIL] ", name, " :: ", detail);
   }
}

void OnStart()
{
   g_passCount = 0;
   g_failCount = 0;

   // 1. Immutable safety invariants
   AssertTrue(
      "SAFETY_INVARIANTS",
      (!AFTS_TRADING_AUTHORIZED && !AFTS_EXECUTION_ENABLED && !AFTS_DEMO_ORDER_PERMISSION && !AFTS_LIVE_ORDER_PERMISSION),
      "All read-only permission macros strictly false"
   );

   // 2. Frame vectors matching contracts/fixtures/ifc07_protocol_vectors.json
   uchar hdr[];
   string err = "";
   bool encOk = AftsEncodeFrameHeader(2, hdr, err);
   AssertTrue(
      "FRAME-01-BE-TINY-ENC",
      encOk && ArraySize(hdr) == 4 && hdr[0] == 0x00 && hdr[1] == 0x00 && hdr[2] == 0x00 && hdr[3] == 0x02,
      "uint32 BE header for len=2"
   );

   uint decLen = 0;
   bool decOk = AftsDecodeFrameHeader(hdr, 4, decLen, err);
   AssertTrue("FRAME-01-BE-TINY-DEC", decOk && decLen == 2, "Decoded len=2");

   bool zeroOk = AftsEncodeFrameHeader(0, hdr, err);
   AssertTrue("FRAME-02-ZERO-LEN", !zeroOk && err == AFTS_ERR_FRAME_ZERO_LENGTH, err);

   bool hugeOk = AftsEncodeFrameHeader(AFTS_MAX_FRAME_SIZE_BYTES + 1, hdr, err);
   AssertTrue("FRAME-03-OVERSIZED", !hugeOk && err == AFTS_ERR_FRAME_TOO_LARGE, err);

   uchar truncHdr[3] = {0x00, 0x00, 0x05};
   bool truncOk = AftsDecodeFrameHeader(truncHdr, 3, decLen, err);
   AssertTrue("FRAME-04-TRUNCATED-HDR", !truncOk && err == AFTS_ERR_FRAME_TRUNCATED, err);

   // 3. Full 17-message READ-ONLY allowlist parity
   const string allowed[17] = {
      "HELLO",
      "SERVER_CHALLENGE",
      "CLIENT_PROOF",
      "CLIENT_CHALLENGE",
      "SERVER_PROOF",
      "AUTH_OK",
      "READ_TERMINAL_INFO",
      "READ_ACCOUNT_INFO",
      "READ_SYMBOL_INFO",
      "READ_TICK",
      "READ_POSITIONS",
      "READ_ORDERS",
      "READ_HISTORY",
      "READ_BROKER_PROFILE",
      "HEARTBEAT",
      "CLOSE",
      "ERROR"
   };
   for(int i = 0; i < 17; i++)
   {
      bool ok = AftsIsAllowedReadOnlyMessageType(allowed[i], err);
      AssertTrue("ALLOW_" + allowed[i], ok && err == "", "Accepted");
   }

   // 4. Full 12 forbidden command rejections
   const string forbidden[12] = {
      "SEND_ORDER",
      "ORDER_SEND",
      "ORDER_CHECK",
      "ORDER_MODIFY",
      "ORDER_DELETE",
      "MODIFY_POSITION",
      "CLOSE_POSITION",
      "MODIFY_SL_TP",
      "EXECUTE_TRADE",
      "EXECUTION_AUTH",
      "RUN_COMMAND",
      "UNKNOWN_CMD"
   };
   for(int j = 0; j < 12; j++)
   {
      bool ok = AftsIsAllowedReadOnlyMessageType(forbidden[j], err);
      AssertTrue("REJECT_" + forbidden[j], !ok && err == AFTS_ERR_UNSUPPORTED_OPERATION, err);
   }

   // 5. Constant-time comparison helper
   AssertTrue("CT_EQ_TRUE", AftsConstantTimeEquals("abcdef0123", "abcdef0123"), "Equal strings match");
   AssertTrue("CT_EQ_FALSE", !AftsConstantTimeEquals("abcdef0123", "abcdef0124"), "Differing strings fail");
   AssertTrue("CT_EQ_LEN", !AftsConstantTimeEquals("abc", "abcd"), "Different lengths fail");

   PrintFormat(
      "AFTS_IFC07_PARITY_SUMMARY pass=%d fail=%d trading_authorized=false execution_enabled=false",
      g_passCount,
      g_failCount
   );
}
//+------------------------------------------------------------------+
