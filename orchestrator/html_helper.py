def get_service_landing_html(service_name: str, port: int, description: str, endpoints: list) -> bytes:
    endpoints_html = ""
    for ep in endpoints:
        method = ep.get("method", "GET")
        path = ep.get("path", "/")
        desc = ep.get("desc", "")
        auth = ep.get("auth", "No")
        badge_color = "#0284c7" if method == "GET" else ("#16a34a" if method == "POST" else "#ea580c")
        link = f"<a href='{path}' style='color: #0284c7; font-weight: 600; text-decoration: none;'>{path}</a>" if method == "GET" else f"<code>{path}</code>"
        
        endpoints_html += f"""
        <tr>
            <td><span style='background: {badge_color}; color: white; padding: 2px 8px; border-radius: 4px; font-size: 12px; font-weight: bold;'>{method}</span></td>
            <td>{link}</td>
            <td>{desc}</td>
            <td><span style='background: {"#fee2e2; color: #991b1b;" if auth == "Bearer JWT" else "#f1f5f9; color: #475569;"} padding: 2px 6px; border-radius: 4px; font-size: 11px;'>{auth}</span></td>
        </tr>
        """

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>{service_name} - MediCare</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #f8fafc; color: #0f172a; margin: 0; padding: 30px; }}
        .container {{ max-width: 900px; margin: 0 auto; background: white; border-radius: 12px; border: 1px solid #e2e8f0; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.05); padding: 30px; }}
        .header {{ display: flex; justify-content: space-between; align-items: center; border-bottom: 2px solid #f1f5f9; padding-bottom: 20px; margin-bottom: 20px; }}
        .title {{ font-size: 22px; font-weight: 700; color: #0369a1; }}
        .badge-up {{ background: #dcfce7; color: #166534; padding: 6px 14px; border-radius: 20px; font-weight: 700; font-size: 13px; display: inline-flex; align-items: center; gap: 6px; }}
        .dot {{ width: 8px; height: 8px; background: #16a34a; border-radius: 50%; }}
        .desc {{ font-size: 15px; color: #475569; line-height: 1.6; margin-bottom: 25px; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 15px; }}
        th, td {{ padding: 12px 14px; border-bottom: 1px solid #e2e8f0; text-align: left; font-size: 14px; }}
        th {{ background: #f8fafc; color: #64748b; font-weight: 600; }}
        .gateway-banner {{ background: #eff6ff; border: 1px solid #bfdbfe; border-radius: 8px; padding: 16px; margin-top: 25px; font-size: 14px; color: #1e40af; }}
        .gateway-banner a {{ color: #1d4ed8; font-weight: 700; text-decoration: underline; }}
        .footer {{ margin-top: 25px; font-size: 12px; color: #94a3b8; text-align: center; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <div>
                <div class="title">🏥 {service_name}</div>
                <div style="font-size: 13px; color: #64748b; margin-top: 4px;">Direct Port: <strong>{port}</strong> | MediCare SOA Microservices</div>
            </div>
            <div class="badge-up"><span class="dot"></span> UP & ACTIVE</div>
        </div>

        <div class="desc">{description}</div>

        <h3>Available REST Endpoints</h3>
        <table>
            <thead>
                <tr>
                    <th>Method</th>
                    <th>Path</th>
                    <th>Description</th>
                    <th>Security</th>
                </tr>
            </thead>
            <tbody>
                {endpoints_html}
            </tbody>
        </table>

        <div class="gateway-banner">
            🚀 <strong>Client Routing Note:</strong> In production SOA microservices, clients communicate through the central <a href="http://localhost:8080" target="_blank">API Gateway (Port 8080)</a>. The Gateway provides token verification, load balancing, and routes requests to this service.
        </div>

        <div class="footer">
            MediCare Health Alliances Platform • Netflix Eureka Discovery Registered • PS036
        </div>
    </div>
</body>
</html>"""
    return html.encode('utf-8')
