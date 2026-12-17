// All widget CSS lives inside the shadow root. `:host{all:initial}` cuts inherited host-page styles;
// the !important on :host wins over host-page rules aimed at the host element (shadow context wins for important).
export const CSS = `
:host{all:initial!important;display:block!important;position:fixed!important;top:auto!important;left:auto!important;right:0!important;bottom:0!important;width:0!important;height:0!important;margin:0!important;padding:0!important;border:0!important;overflow:visible!important;z-index:2147483000!important;contain:none!important;transform:none!important;visibility:visible!important;opacity:1!important}
*,*::before,*::after{box-sizing:border-box}
.r{all:initial;font-family:var(--sc-font,inherit);font-size:14px;line-height:1.45;color:#1f2937;-webkit-font-smoothing:antialiased;--c:#4b54b4;--ct:#fff;--side:right}
button{all:unset;box-sizing:border-box;cursor:pointer;font:inherit;color:inherit;-webkit-tap-highlight-color:transparent}
button:focus-visible,a:focus-visible,textarea:focus-visible{outline:2px solid var(--c);outline-offset:2px}
svg{display:block;width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.lw{position:fixed;bottom:calc(20px + env(safe-area-inset-bottom,0px));right:calc(20px + env(safe-area-inset-right,0px));display:flex;align-items:center;gap:10px;flex-direction:row-reverse}
.left .lw{right:auto;left:calc(20px + env(safe-area-inset-left,0px));flex-direction:row}
.ln{width:56px;height:56px;border-radius:50%;background:var(--c);color:var(--ct);display:flex;align-items:center;justify-content:center;box-shadow:0 6px 20px rgba(0,0,0,.22);transition:transform .15s ease}
.ln:hover{transform:scale(1.06)}
.ln svg{width:26px;height:26px}
.ln .x{display:none}.open .ln .x{display:block}.open .ln .ch{display:none}
.pill{background:#fff;color:#111827;border-radius:999px;padding:9px 14px;font-size:14px;font-weight:600;box-shadow:0 4px 16px rgba(0,0,0,.16);white-space:nowrap;max-width:240px;overflow:hidden;text-overflow:ellipsis}
.open .pill,.pill:empty{display:none}
.win{position:fixed;bottom:calc(88px + env(safe-area-inset-bottom,0px));right:calc(20px + env(safe-area-inset-right,0px));width:380px;height:min(620px,calc(100vh - 112px));max-height:calc(100vh - 112px);background:#fff;border-radius:16px;box-shadow:0 12px 48px rgba(0,0,0,.24);display:flex;flex-direction:column;overflow:hidden;opacity:0;transform:translateY(16px) scale(.98);transform-origin:bottom right;visibility:hidden;pointer-events:none;transition:opacity .2s ease,transform .2s ease,visibility 0s linear .2s}
.left .win{right:auto;left:calc(20px + env(safe-area-inset-left,0px));transform-origin:bottom left}
.open .win{opacity:1;transform:none;visibility:visible;pointer-events:auto;transition:opacity .2s ease,transform .2s ease,visibility 0s}
.hd{background:var(--c);color:var(--ct);padding:14px 10px 14px 16px;display:flex;align-items:center;gap:10px;flex:none}
.av{width:36px;height:36px;border-radius:50%;background:rgba(255,255,255,.22);display:flex;align-items:center;justify-content:center;font-weight:600;font-size:16px;flex:none;text-transform:uppercase}
.dark .av{background:rgba(0,0,0,.12)}
.ht{flex:1;min-width:0}
.ti{font-weight:600;font-size:15px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.st{font-size:12px;opacity:.85;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.hb{width:34px;height:34px;border-radius:8px;display:flex;align-items:center;justify-content:center;flex:none}
.hb:hover{background:rgba(127,127,127,.22)}
.ls{flex:1;overflow-y:auto;overscroll-behavior:contain;padding:16px 14px 8px;background:#f7f8fa;display:flex;flex-direction:column;gap:10px;position:relative}
.m{display:flex;flex-direction:column;max-width:85%;align-self:flex-start}
.m.u{align-self:flex-end;align-items:flex-end}
.bb{padding:9px 13px;border-radius:14px;background:#fff;color:#1f2937;border:1px solid #e5e7eb;word-wrap:break-word;overflow-wrap:anywhere;white-space:normal}
.u .bb{background:var(--c);color:var(--ct);border-color:transparent;border-bottom-right-radius:4px;white-space:pre-wrap}
.b .bb{border-bottom-left-radius:4px}
.bb p{margin:0}.bb p+p,.bb p+ul,.bb p+ol,.bb ul+p,.bb ol+p{margin-top:8px}
.bb ul,.bb ol{margin:4px 0;padding-left:20px}.bb li{margin:2px 0}
.bb strong{font-weight:500}
.bb a{color:inherit;text-decoration:underline;word-break:break-all}
.b .bb a{color:var(--c)}
.tm{font-size:11px;color:#6b7280;margin:3px 4px 0}
.src{margin-top:6px;font-size:12px;color:#4b5563;display:flex;flex-direction:column;gap:3px;padding:0 4px}
.src b{font-weight:500}
.src a{color:var(--c);text-decoration:none;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;display:block;max-width:100%}
.src a:hover{text-decoration:underline}
.err .bb{background:#fef2f2;border-color:#fecaca;color:#991b1b}
.rt{margin-top:6px;align-self:flex-start;padding:5px 12px;border-radius:999px;border:1px solid #fca5a5;background:#fff;color:#991b1b;font-size:12px;font-weight:600}
.rt:hover{background:#fee2e2}
.dots{display:flex;gap:4px;padding:4px 0}
.dots i{width:7px;height:7px;border-radius:50%;background:#9ca3af;animation:sc-b 1.2s infinite ease-in-out}
.dots i:nth-child(2){animation-delay:.15s}.dots i:nth-child(3){animation-delay:.3s}
@keyframes sc-b{0%,60%,100%{transform:translateY(0);opacity:.5}30%{transform:translateY(-4px);opacity:1}}
.jump{position:absolute;left:50%;bottom:118px;transform:translateX(-50%);background:#374151;color:#fff;font-size:12px;padding:6px 12px;border-radius:999px;box-shadow:0 4px 12px rgba(0,0,0,.2);display:none}
.jump.on{display:block}
.ft{flex:none;border-top:1px solid #e5e7eb;background:#fff;padding:10px 12px calc(6px + env(safe-area-inset-bottom,0px))}
.fm{display:flex;align-items:flex-end;gap:8px;margin:0}
textarea{all:unset;box-sizing:border-box;flex:1;min-height:40px;max-height:116px;padding:9px 12px;border:1px solid #d1d5db;border-radius:12px;font:inherit;font-size:14px;line-height:20px;color:#111827;background:#fff;resize:none;overflow-y:auto;white-space:pre-wrap;word-wrap:break-word}
textarea:focus{border-color:var(--c)}
textarea:disabled{background:#f3f4f6;color:#6b7280;cursor:not-allowed}
textarea::placeholder{color:#9ca3af}
.sd{width:40px;height:40px;border-radius:12px;background:var(--c);color:var(--ct);display:flex;align-items:center;justify-content:center;flex:none}
.sd[disabled]{opacity:.4;cursor:default}
.meta{display:flex;justify-content:space-between;align-items:center;font-size:11px;color:#9ca3af;margin-top:6px;min-height:14px}
.cnt{color:#b45309}.cnt.over{color:#b91c1c}
.pw a{color:#6b7280;text-decoration:none}.pw a:hover{text-decoration:underline}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
@media (max-width:480px){
.win{inset:0;width:100%;height:100%;max-height:none;border-radius:0;bottom:0;right:0;left:0;top:0}
.left .win{left:0}
.open .lw{display:none}
.pill{display:none}
textarea{font-size:16px}
.hd{padding-top:calc(12px + env(safe-area-inset-top,0px))}
}
@media (prefers-reduced-motion:reduce){.win,.open .win,.ln{transition:none!important}.dots i{animation:none}}
`;
