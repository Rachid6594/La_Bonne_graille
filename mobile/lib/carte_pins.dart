import 'dart:math' as math;
import 'dart:typed_data';
import 'dart:ui' as ui;

import 'package:flutter/material.dart';
import 'package:flutter_svg/flutter_svg.dart';
import 'package:http/http.dart' as http;

import 'api/config.dart';

/// Identifiant MapLibre sûr (pas de `#`, `:`, `/` — sinon pastille rose de secours).
String idImagePin({
  required Color couleur,
  required String iconUrl,
  required bool selectionne,
}) {
  final raw = '${couleur.toARGB32()}|$iconUrl|${selectionne ? 1 : 0}';
  return 'gm_pin_${raw.hashCode.toUnsigned(32).toRadixString(16)}';
}

/// Remplace localhost par l’hôte API (le téléphone ne joint pas 127.0.0.1).
String normaliserUrlMedia(String url) {
  if (url.isEmpty) return url;
  final u = Uri.tryParse(url);
  if (u == null || !u.hasScheme) {
    final base = apiBaseUrl.endsWith('/') ? apiBaseUrl : '$apiBaseUrl/';
    return Uri.parse(base).resolve(url).toString();
  }
  if (u.host == '127.0.0.1' || u.host == 'localhost') {
    final base = Uri.parse(apiBaseUrl);
    return u
        .replace(
          host: base.host,
          port: base.hasPort ? base.port : null,
        )
        .toString();
  }
  return url;
}

bool _estRaster(String url) {
  final u = url.toLowerCase();
  if (u.contains('.svg')) return false;
  if (RegExp(r'\.png(\?|$)').hasMatch(u)) return true;
  if (u.contains('/media/') && !u.contains('.svg')) return true;
  return false;
}

/// Pastille comme le site : PNG media en « bare », SVG bibliothèque sur anneau blanc.
Future<Uint8List> fabriquerPin({
  required Color couleur,
  Uint8List? iconBytes,
  String iconUrl = '',
  bool selectionne = false,
  double pixelRatio = 2,
}) async {
  final bare = iconBytes != null &&
      iconBytes.isNotEmpty &&
      _estRaster(iconUrl);
  final logical = bare
      ? (selectionne ? 56.0 : 48.0)
      : (selectionne ? 48.0 : 40.0);
  final size = (logical * pixelRatio).round();
  final recorder = ui.PictureRecorder();
  final canvas = Canvas(recorder);

  if (bare) {
    await _peindreIcone(
      canvas,
      iconBytes,
      iconUrl,
      Size(size.toDouble(), size.toDouble()),
      inset: 0,
    );
  } else {
    final center = Offset(size / 2, size / 2);
    final radius = size / 2 - 2 * pixelRatio;
    canvas.drawCircle(center, radius, Paint()..color = Colors.white);
    canvas.drawCircle(
      center,
      radius,
      Paint()
        ..color = couleur
        ..style = PaintingStyle.stroke
        ..strokeWidth = 3 * pixelRatio,
    );
    if (iconBytes != null && iconBytes.isNotEmpty) {
      final side = size * 0.68;
      await _peindreIcone(
        canvas,
        iconBytes,
        iconUrl,
        Size(size.toDouble(), size.toDouble()),
        inset: (size - side) / 2,
      );
    }
  }

  final picture = recorder.endRecording();
  final image = await picture.toImage(size, size);
  final data = await image.toByteData(format: ui.ImageByteFormat.png);
  image.dispose();
  return data!.buffer.asUint8List();
}

Future<void> _peindreIcone(
  Canvas canvas,
  Uint8List bytes,
  String url,
  Size size, {
  required double inset,
}) async {
  final dst = Rect.fromLTWH(
    inset,
    inset,
    size.width - inset * 2,
    size.height - inset * 2,
  );
  if (url.toLowerCase().contains('.svg') || _sembleSvg(bytes)) {
    try {
      final pictureInfo = await vg.loadPicture(
        SvgBytesLoader(bytes),
        null,
      );
      final srcW = pictureInfo.size.width;
      final srcH = pictureInfo.size.height;
      final scale = math.min(dst.width / srcW, dst.height / srcH);
      final w = srcW * scale;
      final h = srcH * scale;
      final left = dst.left + (dst.width - w) / 2;
      final top = dst.top + (dst.height - h) / 2;
      canvas.save();
      canvas.translate(left, top);
      canvas.scale(scale);
      canvas.drawPicture(pictureInfo.picture);
      canvas.restore();
      pictureInfo.picture.dispose();
      return;
    } catch (_) {}
  }
  try {
    final codec = await ui.instantiateImageCodec(bytes);
    final frame = await codec.getNextFrame();
    final icon = frame.image;
    paintImage(canvas: canvas, rect: dst, image: icon, fit: BoxFit.contain);
    icon.dispose();
  } catch (_) {}
}

bool _sembleSvg(Uint8List bytes) {
  if (bytes.isEmpty) return false;
  final head = String.fromCharCodes(
    bytes.take(120).where((b) => b >= 32 && b < 127),
  ).trimLeft().toLowerCase();
  return head.startsWith('<?xml') || head.startsWith('<svg');
}

Future<Uint8List?> telechargerIcone(String url) async {
  final cible = normaliserUrlMedia(url);
  if (cible.isEmpty) return null;
  try {
    final res = await http
        .get(Uri.parse(cible))
        .timeout(const Duration(seconds: 6));
    if (res.statusCode >= 200 && res.statusCode < 300) {
      return res.bodyBytes;
    }
  } catch (_) {}
  return null;
}
