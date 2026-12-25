//+------------------------------------------------------------------+
//|                                   AFTS_ReadOnly_Telemetry_EA.mq5 |
//|     AFTS Phase 2 — Non-Blocking Strict READ-ONLY Telemetry Peer  |
//|                                                                  |
//| SAFETY INVARIANTS (HARD-CODED, IMMUTABLE):                       |
//|   TRADING_AUTHORIZED    = false                                  |
//|   EXECUTION_ENABLED     = false                                  |
//|   DEMO_ORDER_PERMISSION = false                                  |
//|   LIVE_ORDER_PERMISSION = false                                  |
//|                                                                  |
//| Execution model: OnTimer() only. Zero blocking OnTick() waits.   |
//| Localhost binding policy: 127.0.0.1 only (configured by Python   |
//| listener; MQL5 never listens publicly).                          |
//| Note: Not compiled in Linux container; MetaEditor compile check  |
//| is REQUIRED on Windows prior to Gate B sign-off.                 |
//+------------------------------------------------------------------+
#property copyright "AFTS"
#property version   "2.00"
#property strict

#include <AFTS_IFC07_ReadOnly.mqh>

input string InpExpectedAccountLogin = "";
input string InpExpectedBrokerServer = "";
input string InpTerminalId           = "";
input int    InpTimerIntervalMs      = 1000;

int g_lastEpoch   = 0;
int g_lastSeq     = -1;
int g_failCount   = 0;
bool g_lockedOut  = false;

//+------------------------------------------------------------------+
//| Expert initialization — fails closed if identity is unbound.     |
//+------------------------------------------------------------------+
int OnInit()
{
   if(AFTS_TRADING_AUTHORIZED || AFTS_EXECUTION_ENABLED)
   {
      Print("AFTS READ-ONLY INVARIANT VIOLATION — refusing to start.");
      return INIT_FAILED;
   }
   string errCode = "";
   if(!AftsVerifyAccountServerBinding(InpExpectedAccountLogin, InpExpectedBrokerServer, errCode))
   {
      Print("AFTS binding check failed (", errCode, "). Configure expected login/server.");
      return INIT_PARAMETERS_INCORRECT;
   }
   const int intervalMs = (InpTimerIntervalMs < 250) ? 250 : InpTimerIntervalMs;
   if(!EventSetMillisecondTimer(intervalMs))
   {
      Print("AFTS failed to initialize OnTimer.");
      return INIT_FAILED;
   }
   Print("AFTS Read-Only Telemetry EA initialized. TRADING_AUTHORIZED=false EXECUTION_ENABLED=false");
   return INIT_SUCCEEDED;
}

//+------------------------------------------------------------------+
//| Expert deinitialization.                                         |
//+------------------------------------------------------------------+
void OnDeinit(const int reason)
{
   EventKillTimer();
   Print("AFTS Read-Only Telemetry EA stopped. reason=", reason);
}

//+------------------------------------------------------------------+
//| Intentionally empty — zero blocking work on tick path.           |
//+------------------------------------------------------------------+
void OnTick()
{
   // Read-only telemetry polling runs exclusively in OnTimer().
}

//+------------------------------------------------------------------+
//| Non-blocking read-only timer tick.                               |
//+------------------------------------------------------------------+
void OnTimer()
{
   if(g_lockedOut)
   {
      return;
   }
   string errCode = "";
   if(!AftsVerifyAccountServerBinding(InpExpectedAccountLogin, InpExpectedBrokerServer, errCode))
   {
      g_failCount++;
      Print("AFTS identity drift detected (", errCode, ").");
      if(g_failCount >= AFTS_MAX_FAILURES_LOCKOUT)
      {
         g_lockedOut = true;
         EventKillTimer();
      }
      return;
   }
   // Read-only health observation only; socket session loop activates
   // only after DPAPI secret provisioning & MetaEditor verification on Windows.
   const bool connected = (bool)TerminalInfoInteger(TERMINAL_CONNECTED);
   if(!connected)
   {
      return;
   }
   g_failCount = 0;
}

//+------------------------------------------------------------------+
//| Reject every unsupported or non-read-only command message.       |
//+------------------------------------------------------------------+
string AftsHandleIncomingCommandType(const string msgType)
{
   string errCode = "";
   if(!AftsIsAllowedReadOnlyMessageType(msgType, errCode))
   {
      return AftsBuildErrorPayloadJson(AFTS_ERR_READ_ONLY_MODE, "Command rejected in READ_ONLY mode");
   }
   return "";
}
//+------------------------------------------------------------------+
