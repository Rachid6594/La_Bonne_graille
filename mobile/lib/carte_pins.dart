import 'dart:io';
import 'dart:math' as math;
import 'dart:typed_data';
import 'dart:ui' as ui;

import 'package:flutter/material.dart';
import 'package:flutter_svg/flutter_svg.dart';
import 'package:http/http.dart' as http;
import 'package:path_provider/path_provider.dart';

import 'api/config.dart';

/// Identifiant MapLibre sûr (pas de `#`, `:`, `/`, sinon pastille rose de secours).
String idImagePin({
  required Color couleur,
  required String iconUrl,
  required bool selectionne,
}) {
  final raw = '${couleur.toARGB32()}|$iconUrl|${selectionne ? 1 : 0}';
  return 'gm_pin_${raw.hashCode.toUnsigned(32).toRadixString(16)}';
}

/// Remplace localhost par l'hôte API (le téléphone ne joint pas 127.0.0.1).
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

Future<Directory> _dossierIcones() async {
  final root = await getApplicationSupportDirectory();
  final dir = Directory('${root.path}/icones_cat');
  if (!await dir.exists()) {
    await dir.create(recursive: true);
  }
  return dir;
}

String _cleIcone(String url) =>
    url.hashCode.toUnsigned(32).toRadixString(16);

Future<File> _fichierIcone(String url) async {
  final dir = await _dossierIcones();
  return File('${dir.path}/${_cleIcone(url)}');
}

Future<Uint8List?> lireIconeCache(String url) async {
  final cible = normaliserUrlMedia(url);
  if (cible.isEmpty) return null;
  try {
    final f = await _fichierIcone(cible);
    if (await f.exists()) {
      final bytes = await f.readAsBytes();
      if (bytes.isNotEmpty) return bytes;
    }
  } catch (_) {}
  return null;
}

Future<void> ecrireIconeCache(String url, Uint8List bytes) async {
  if (bytes.isEmpty) return;
  final cible = normaliserUrlMedia(url);
  if (cible.isEmpty) return;
  try {
    final f = await _fichierIcone(cible);
    await f.writeAsBytes(bytes, flush: true);
  } catch (_) {}
}

/// Sert le cache disque d’abord (hors ligne immédiat) ; sinon télécharge.
Future<Uint8List?> telechargerIcone(
  String url, {
  bool forcerReseau = false,
}) async {
  final cible = normaliserUrlMedia(url);
  if (cible.isEmpty) return null;
  if (!forcerReseau) {
    final cache = await lireIconeCache(cible);
    if (cache != null && cache.isNotEmpty) return cache;
  }
  try {
    final res = await http
        .get(Uri.parse(cible))
        .timeout(const Duration(seconds: 4));
    if (res.statusCode >= 200 && res.statusCode < 300) {
      final bytes = res.bodyBytes;
      await ecrireIconeCache(cible, bytes);
      return bytes;
    }
  } catch (_) {
    // Hors ligne / timeout.
  }
  return lireIconeCache(cible);
}

/// Précharge / rafraîchit les icônes catégories / pins quand le réseau répond.
Future<void> prechargerIcones(Iterable<String> urls) async {
  final vues = <String>{};
  for (final raw in urls) {
    final url = normaliserUrlMedia(raw);
    if (url.isEmpty || !vues.add(url)) continue;
    await telechargerIcone(url, forcerReseau: true);
  }
}

/// Image catégorie qui préfère le cache disque (OK hors ligne).
class IconeCachee extends StatefulWidget {
  const IconeCachee({
    super.key,
    required this.url,
    this.width = 18,
    this.height = 18,
    this.color,
    this.fallback,
  });

  final String url;
  final double width;
  final double height;
  final Color? color;
  final Widget? fallback;

  @override
  State<IconeCachee> createState() => _IconeCacheeState();
}

class _IconeCacheeState extends State<IconeCachee> {
  Uint8List? _bytes;
  bool _svg = false;

  @override
  void initState() {
    super.initState();
    _charger();
  }

  @override
  void didUpdateWidget(covariant IconeCachee oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.url != widget.url) _charger();
  }

  Future<void> _charger() async {
    final bytes = await telechargerIcone(widget.url);
    if (!mounted) return;
    setState(() {
      _bytes = bytes;
      _svg = bytes != null &&
          (widget.url.toLowerCase().contains('.svg') || _sembleSvg(bytes));
    });
  }

  @override
  Widget build(BuildContext context) {
    final bytes = _bytes;
    final fallback = widget.fallback ??
        Icon(Icons.restaurant, size: widget.width - 2, color: widget.color);
    if (bytes == null || bytes.isEmpty) return fallback;
    if (_svg) {
      return SvgPicture.memory(
        bytes,
        width: widget.width,
        height: widget.height,
        colorFilter: widget.color == null
            ? null
            : ColorFilter.mode(widget.color!, BlendMode.srcIn),
        placeholderBuilder: (_) => fallback,
      );
    }
    return Image.memory(
      bytes,
      width: widget.width,
      height: widget.height,
      fit: BoxFit.contain,
      errorBuilder: (_, _, _) => fallback,
    );
  }
}
