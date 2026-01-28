import 'package:flutter/material.dart';
import 'package:webview_flutter/webview_flutter.dart';

/// 高德地图 WebView 组件
class AMapWidget extends StatefulWidget {
  final double centerLat;
  final double centerLng;
  final int zoom;
  final List<MapMarker>? markers;
  final List<MapRoute>? routes;

  const AMapWidget({
    super.key,
    required this.centerLat,
    required this.centerLng,
    this.zoom = 12,
    this.markers,
    this.routes,
  });

  @override
  State<AMapWidget> createState() => _AMapWidgetState();
}

class _AMapWidgetState extends State<AMapWidget> {
  late final WebViewController controller;

  @override
  void initState() {
    super.initState();
    _initWebView();
  }

  void _initWebView() {
    controller = WebViewController()
      ..setJavaScriptMode(JavaScriptMode.unrestricted)
      ..loadHtmlString(_generateMapHtml());
  }

  String _generateMapHtml() {
    // 生成标记点的 JavaScript 代码
    String markersJs = '';
    if (widget.markers != null && widget.markers!.isNotEmpty) {
      for (var i = 0; i < widget.markers!.length; i++) {
        final marker = widget.markers![i];
        final safeTitle = marker.title.replaceAll("'", "\\'").replaceAll('\n', ' ');
        final orderNum = marker.order ?? (i + 1);
        markersJs += '''
          var marker$i = new AMap.Marker({
            position: new AMap.LngLat(${marker.lng}, ${marker.lat}),
            title: '$safeTitle',
            label: {
              content: '<div style="background: #4A90E2; color: white; padding: 4px 8px; border-radius: 4px; font-size: 12px;">$orderNum</div>',
              offset: new AMap.Pixel(0, -30)
            }
          });
          map.add(marker$i);
        ''';
      }
    }

    // 生成路线的 JavaScript 代码
    String routesJs = '';
    if (widget.routes != null && widget.routes!.isNotEmpty) {
      for (var i = 0; i < widget.routes!.length; i++) {
        final route = widget.routes![i];
        final pathString = route.points
            .map((p) => '[${p.lng}, ${p.lat}]')
            .join(',');
        routesJs += '''
          var polyline$i = new AMap.Polyline({
            path: [$pathString],
            strokeColor: '#4A90E2',
            strokeWeight: 4,
            strokeOpacity: 0.8
          });
          map.add(polyline$i);
        ''';
      }
    }

    return '''
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
  <style>
    body, html, #container {
      margin: 0;
      padding: 0;
      width: 100%;
      height: 100%;
    }
  </style>
  <script src="https://webapi.amap.com/maps?v=2.0&key=476f2a1254a75e35740c3551683deddb"></script>
</head>
<body>
  <div id="container"></div>
  <script>
    var map = new AMap.Map('container', {
      zoom: ${widget.zoom},
      center: [${widget.centerLng}, ${widget.centerLat}],
      mapStyle: 'amap://styles/normal'
    });

    // 添加缩放控件
    map.addControl(new AMap.Scale());
    map.addControl(new AMap.ToolBar());

    // 添加标记点
    $markersJs

    // 添加路线
    $routesJs
  </script>
</body>
</html>
    ''';
  }

  @override
  Widget build(BuildContext context) {
    return WebViewWidget(controller: controller);
  }
}

/// 地图标记点
class MapMarker {
  final double lat;
  final double lng;
  final String title;
  final int? order;

  MapMarker({
    required this.lat,
    required this.lng,
    required this.title,
    this.order,
  });
}

/// 地图路线
class MapRoute {
  final List<MapPoint> points;

  MapRoute({required this.points});
}

/// 地图坐标点
class MapPoint {
  final double lat;
  final double lng;

  MapPoint({required this.lat, required this.lng});
}
