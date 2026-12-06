// Clash Verge 全局扩展脚本：让 Tailscale 的域名不走 fake-ip，返回真实地址。
// 为什么：Tailscale 联网时绕开 Clash 的 TUN 网卡、直接从 Wi-Fi 出去，
// 拿到 198.18.x.x 的假地址就连不上，Rex 会一直卡在 "Preparing to sign in…"。
// 只影响下面两个域名，其他网站（包括 Claude Code 连的 Anthropic）照旧走代理。

function main(config, profileName) {
  if (config.dns) {
    var filter = config.dns["fake-ip-filter"] || [];
    var extra = ["+.tailscale.com", "+.tailscale.io"];
    for (var i = 0; i < extra.length; i++) {
      if (filter.indexOf(extra[i]) === -1) filter.push(extra[i]);
    }
    config.dns["fake-ip-filter"] = filter;
  }
  return config;
}
