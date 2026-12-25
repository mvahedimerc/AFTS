//+------------------------------------------------------------------+
//|                                          AFTS_IFC07_ReadOnly.mqh |
//|           AFTS Phase 2 — IFC-07 Strict READ-ONLY Protocol Header |
//|                                                                  |
//| Parity contract with core/broker/ifc07.py and                    |
//| contracts/fixtures/ifc07_protocol_vectors.json                   |
//|                                                                  |
//| SECURITY AXIOM: HMAC-SHA256 provides integrity & authentication  |
//| ONLY — NOT confidentiality. Loopback TCP (127.0.0.1) is NOT      |
//| protected against same-host malware or privileged processes.     |
//|                                                                  |
//| SAFETY INVARIANTS:                                               |
//|   TRADING_AUTHORIZED    = false                                  |
//|   EXECUTION_ENABLED     = false                                  |
//|   DEMO_ORDER_PERMISSION = false                                  |
//|   LIVE_ORDER_PERMISSION = false                                  |
//+------------------------------------------------------------------+
#ifndef AFTS_IFC07_READONLY_MQH
#define AFTS_IFC07_READONLY_MQH

#property strict

#define AFTS_PROTOCOL_VERSION_MAJOR    1
#define AFTS_PROTOCOL_VERSION_MINOR    0
#define AFTS_PROTOCOL_VERSION_STR      "1.0"

#define AFTS_FRAME_HEADER_SIZE         4
#define AFTS_MAX_FRAME_SIZE_BYTES      1048576
#define AFTS_CLOCK_SKEW_SECONDS        30
#define AFTS_IDLE_TIMEOUT_SECONDS      60
#define AFTS_SESSION_TTL_SECONDS       3600
#define AFTS_MAX_FAILURES_LOCKOUT      5

#define AFTS_TRADING_AUTHORIZED        false
#define AFTS_EXECUTION_ENABLED         false
#define AFTS_DEMO_ORDER_PERMISSION     false
#define AFTS_LIVE_ORDER_PERMISSION     false

// Canonical error code constants matching Python IFC07ErrorCode
#define AFTS_ERR_FRAME_ZERO_LENGTH     "ERR_FRAME_ZERO_LENGTH"
#define AFTS_ERR_FRAME_TOO_LARGE       "ERR_FRAME_TOO_LARGE"
#define AFTS_ERR_FRAME_TRUNCATED       "ERR_FRAME_TRUNCATED"
#define AFTS_ERR_UNEXPECTED_EOF        "ERR_UNEXPECTED_EOF"
#define AFTS_ERR_SCHEMA_INVALID        "ERR_SCHEMA_INVALID"
#define AFTS_ERR_FLOAT_FORBIDDEN       "ERR_FLOAT_FORBIDDEN"
#define AFTS_ERR_VERSION_MISMATCH      "ERR_VERSION_MISMATCH"
#define AFTS_ERR_AUTH_FAILED           "ERR_AUTH_FAILED"
#define AFTS_ERR_LOCKED_OUT            "ERR_LOCKED_OUT"
#define AFTS_ERR_UNAUTHORIZED_ACCOUNT  "ERR_UNAUTHORIZED_ACCOUNT"
#define AFTS_ERR_REPLAY                "ERR_REPLAY"
#define AFTS_ERR_STALE_EPOCH           "ERR_STALE_EPOCH"
#define AFTS_ERR_SEQ_GAP               "ERR_SEQ_GAP"
#define AFTS_ERR_CLOCK_SKEW            "ERR_CLOCK_SKEW"
#define AFTS_ERR_MESSAGE_EXPIRED       "ERR_MESSAGE_EXPIRED"
#define AFTS_ERR_SESSION_EXPIRED       "ERR_SESSION_EXPIRED"
#define AFTS_ERR_IDLE_TIMEOUT          "ERR_IDLE_TIMEOUT"
#define AFTS_ERR_READ_ONLY_MODE        "ERR_READ_ONLY_MODE"
#define AFTS_ERR_UNSUPPORTED_OPERATION "ERR_UNSUPPORTED_OPERATION"
#define AFTS_ERR_SESSION_NOT_AUTH      "ERR_SESSION_NOT_AUTHENTICATED"
#define AFTS_ERR_SESSION_CLOSED        "ERR_SESSION_CLOSED"

//+------------------------------------------------------------------+
//| Encode uint32 length as 4-byte unsigned big-endian header.       |
//| Rejects zero-length and oversized (> 1 MiB) payloads.            |
//+------------------------------------------------------------------+
bool AftsEncodeFrameHeader(const uint payloadLen, uchar &headerOut[], string &errCode)
{
   if(payloadLen == 0)
   {
      errCode = AFTS_ERR_FRAME_ZERO_LENGTH;
      return false;
   }
   if(payloadLen > AFTS_MAX_FRAME_SIZE_BYTES)
   {
      errCode = AFTS_ERR_FRAME_TOO_LARGE;
      return false;
   }
   ArrayResize(headerOut, AFTS_FRAME_HEADER_SIZE);
   headerOut[0] = (uchar)((payloadLen >> 24) & 0xFF);
   headerOut[1] = (uchar)((payloadLen >> 16) & 0xFF);
   headerOut[2] = (uchar)((payloadLen >> 8) & 0xFF);
   headerOut[3] = (uchar)(payloadLen & 0xFF);
   errCode = "";
   return true;
}

//+------------------------------------------------------------------+
//| Decode 4-byte unsigned big-endian header BEFORE allocation.      |
//| Fails closed on truncated, zero-length, or > 1 MiB frames.       |
//+------------------------------------------------------------------+
bool AftsDecodeFrameHeader(
   const uchar &rawHeader[],
   const int availableBytes,
   uint &payloadLenOut,
   string &errCode
)
{
   payloadLenOut = 0;
   if(availableBytes < AFTS_FRAME_HEADER_SIZE || ArraySize(rawHeader) < AFTS_FRAME_HEADER_SIZE)
   {
      errCode = AFTS_ERR_FRAME_TRUNCATED;
      return false;
   }
   const uint b0 = (uint)rawHeader[0];
   const uint b1 = (uint)rawHeader[1];
   const uint b2 = (uint)rawHeader[2];
   const uint b3 = (uint)rawHeader[3];
   const uint len = (b0 << 24) | (b1 << 16) | (b2 << 8) | b3;
   if(len == 0)
   {
      errCode = AFTS_ERR_FRAME_ZERO_LENGTH;
      return false;
   }
   if(len > AFTS_MAX_FRAME_SIZE_BYTES)
   {
      errCode = AFTS_ERR_FRAME_TOO_LARGE;
      return false;
   }
   payloadLenOut = len;
   errCode = "";
   return true;
}

//+------------------------------------------------------------------+
//| Constant-time string comparison (lowercased ASCII hex digests).  |
//+------------------------------------------------------------------+
bool AftsConstantTimeEquals(const string a, const string b)
{
   const int lenA = StringLen(a);
   const int lenB = StringLen(b);
   int diff = lenA ^ lenB;
   const int minLen = (lenA < lenB) ? lenA : lenB;
   for(int i = 0; i < minLen; i++)
   {
      diff |= (StringGetCharacter(a, i) ^ StringGetCharacter(b, i));
   }
   return (diff == 0);
}

//+------------------------------------------------------------------+
//| Strict 17-message Phase 2 READ-ONLY allowlist.                   |
//| Any unknown or mutating message returns false (fail closed).     |
//+------------------------------------------------------------------+
bool AftsIsAllowedReadOnlyMessageType(const string rawType, string &errCode)
{
   string msgType = rawType;
   StringTrimLeft(msgType);
   StringTrimRight(msgType);
   StringToUpper(msgType);

   if(StringLen(msgType) == 0)
   {
      errCode = AFTS_ERR_SCHEMA_INVALID;
      return false;
   }

   if(
      msgType == "HELLO" ||
      msgType == "SERVER_CHALLENGE" ||
      msgType == "CLIENT_PROOF" ||
      msgType == "CLIENT_CHALLENGE" ||
      msgType == "SERVER_PROOF" ||
      msgType == "AUTH_OK" ||
      msgType == "READ_TERMINAL_INFO" ||
      msgType == "READ_ACCOUNT_INFO" ||
      msgType == "READ_SYMBOL_INFO" ||
      msgType == "READ_TICK" ||
      msgType == "READ_POSITIONS" ||
      msgType == "READ_ORDERS" ||
      msgType == "READ_HISTORY" ||
      msgType == "READ_BROKER_PROFILE" ||
      msgType == "HEARTBEAT" ||
      msgType == "CLOSE" ||
      msgType == "ERROR"
   )
   {
      errCode = "";
      return true;
   }

   errCode = AFTS_ERR_UNSUPPORTED_OPERATION;
   return false;
}

//+------------------------------------------------------------------+
//| Validate bound account login and broker server identity.         |
//+------------------------------------------------------------------+
bool AftsVerifyAccountServerBinding(
   const string expectedLogin,
   const string expectedServer,
   string &errCode
)
{
   const string actualLogin = IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN));
   const string actualServer = AccountInfoString(ACCOUNT_SERVER);

   if(StringLen(expectedLogin) == 0 || StringLen(expectedServer) == 0)
   {
      errCode = AFTS_ERR_UNAUTHORIZED_ACCOUNT;
      return false;
   }
   if(
      !AftsConstantTimeEquals(actualLogin, expectedLogin) ||
      !AftsConstantTimeEquals(actualServer, expectedServer)
   )
   {
      errCode = AFTS_ERR_UNAUTHORIZED_ACCOUNT;
      return false;
   }
   errCode = "";
   return true;
}

//+------------------------------------------------------------------+
//| Build standardized fail-closed READ-ONLY error JSON payload.     |
//+------------------------------------------------------------------+
string AftsBuildErrorPayloadJson(const string errCode, const string detail)
{
   return StringFormat(
      "{\"code\":\"%s\",\"detail\":\"%s\",\"read_only\":true,\"trading_authorized\":false}",
      errCode,
      detail
   );
}

#endif // AFTS_IFC07_READONLY_MQH
