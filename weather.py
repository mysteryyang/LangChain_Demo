from typing import Any
import httpx
from mcp.server.fastmcp import FastMCP

# Initialize FastMCP server
mcp = FastMCP("weather",log_level="ERROR") #传入正在创建的MCP Server的名称weather。返回一个对象，取名为MCP。log_level="ERROR"表示不输出日志。

# Constants 导入一些常量
NWS_API_BASE = "https://api.weather.gov" #美国气象局接口
USER_AGENT="weather-app/1.0" #告诉气象局我们是谁，我叫weather-app，版本1.0

async def make_nws_request(url: str) -> dict[str, Any] | None: #接受参数为指定的url
    """Make a request to the NWS API with proper error handling."""
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/geo+json"
    }
    async with httpx.AsyncClient() as client: #通过http库调用url
        try:
            response = await client.get(url, headers=headers, timeout=30.0)
            response.raise_for_status()
            return response.json() #获取调用返回结果
        except Exception:
            return None

def format_alert(feature: dict) -> str: #对预警数据格式化处理
    """Format an alert feature into a readable string."""
    props = feature["properties"]
    return f"""
Event: {props.get('event', 'Unknown')}
Area: {props.get('areaDesc', 'Unknown')}
Severity: {props.get('severity', 'Unknown')}
Description: {props.get('description', 'No description available')}
Instructions: {props.get('instruction', 'No specific instructions provided')}
"""

#第一个Tool
@mcp.tool() #装饰器是把函数装饰为Tool，可以读取函数里面的注释以及参数的含义，以便模型理解函数的最佳时机
async def get_alerts(state: str) -> str: #接收美国周代码，返回天气预警信息
    """Get weather alerts for a US state.

    Args:
        state: Two-letter US state code (e.g. CA, NY)
    """
    url = f"{NWS_API_BASE}/alerts/active/area/{state}"
    data = await make_nws_request(url) #调用美国气象局接口，这里的调用过程就是上面创建的make_nws_request()函数

    if not data or "features" not in data: #对调用结果检测，确保没有失败
        return "Unable to fetch alerts or no alerts found."

    if not data["features"]: #检测调用的地区是否不存在预警信息
        return "No active alerts for this state."

    alerts = [format_alert(feature) for feature in data["features"]] #对预警信息做格式化，通过format_alert()函数取出我们需要的部分
    return "\n---\n".join(alerts)

# 第二个Tool
# 接收经纬度信息，调用气象局接口，获取气象办公室信息（美国很大，不同地区负责的办公室不一样），结果存入points_data，然后取出其中的url再去问气象局
@mcp.tool()
async def get_forecast(latitude: float, longitude: float) -> str:
    """Get weather forecast for a location.

    Args:
        latitude: Latitude of the location
        longitude: Longitude of the location
    """
    # First get the forecast grid endpoint
    points_url = f"{NWS_API_BASE}/points/{latitude},{longitude}"
    points_data = await make_nws_request(points_url)

    if not points_data:
        return "Unable to fetch forecast data for this location."

    # Get the forecast URL from the points response
    forecast_url = points_data["properties"]["forecast"]
    forecast_data = await make_nws_request(forecast_url)

    if not forecast_data:
        return "Unable to fetch detailed forecast."

    # Format the periods into a readable forecast
    periods = forecast_data["properties"]["periods"]
    forecasts = []
    for period in periods[:5]:  # Only show next 5 periods
        forecast = f"""
        
{period['name']}:
Temperature: {period['temperature']}°{period['temperatureUnit']}
Wind: {period['windSpeed']} {period['windDirection']}
Forecast: {period['detailedForecast']}
"""
        forecasts.append(forecast)

    return "\n---\n".join(forecasts)

if __name__ == "__main__":
    # Initialize and run the server
    mcp.run(transport='stdio') #MCP Server与Agent（Cline）沟通的方式，