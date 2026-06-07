# Maps API

所有地图接口均需要登录。未配置高德 Key 时返回外部服务错误。

## GET `/maps/places/search`

地点搜索。查询参数：`keywords`、`city`。

## GET `/maps/places/nearby`

周边搜索。查询参数：`location`、`keywords`、`radius`。

`radius` 范围：100 到 50000 米，默认 3000。

## GET `/maps/routes`

路线规划。查询参数：`origin`、`destination`、`mode`、`city`。`mode` 支持：

- `walking`
- `driving`
- `transit`
- `bicycling`

## GET `/maps/weather`

天气查询。查询参数：`city`。

## GET `/maps/geocode`

地址解析。查询参数：`address`、`city`。

当前地图模块提供正向地址解析，不提供逆地址解析接口。
