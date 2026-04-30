# Maps API

所有地图接口均需要登录。未配置高德 Key 时返回 `fallback=true`，前端可继续展示降级结果。

## GET `/maps/places/search?keywords=宽窄巷子&city=成都`

地点搜索。

## GET `/maps/places/nearby?location=104.0668,30.5728&keywords=咖啡&radius=3000`

周边搜索。

## GET `/maps/routes?origin=104.06,30.57&destination=104.08,30.58&mode=walking&city=成都`

路线规划。`mode` 支持：

- `walking`
- `driving`
- `transit`
- `bicycling`

## GET `/maps/weather?city=成都`

天气查询。

## GET `/maps/geocode?address=成都市宽窄巷子&city=成都`

地址解析。
