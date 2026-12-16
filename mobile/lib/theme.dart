import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

abstract final class Couleurs {
  static const bleu = Color(0xFF2436F5);
  static const rose = Color(0xFFFFAAC4);
  static const citron = Color(0xFFC8F52E);
  static const jaune = Color(0xFFFFD84A);
  static const braise = Color(0xFFFF6A1F);
  static const nuit = Color(0xFF170A10);
  static const nuitClaire = Color(0xFF38222C);
  static const encre = Color(0xFF1A0B12);
  static const gris = Color(0xFF6B5560);
  static const brume = Color(0xFFF3EEF1);
  static const lavande = Color(0xFFC9D0FF);
}

/// Lettres des stickers, des notes et des grands titres.
TextStyle sticker(double taille, {Color couleur = Couleurs.encre}) =>
    GoogleFonts.bagelFatOne(fontSize: taille, color: couleur, height: 1.05);

/// Lettres de tout le reste. À utiliser plutôt que `TextStyle` : chaque graisse
/// d'Outfit est une police à part, qu'il faut demander à GoogleFonts.
TextStyle outfit({
  double? fontSize,
  FontWeight fontWeight = FontWeight.w500,
  Color? color,
  double? height,
}) => GoogleFonts.outfit(
  fontSize: fontSize,
  fontWeight: fontWeight,
  color: color,
  height: height,
  letterSpacing: 0,
);

ThemeData themeGraille() {
  final base = ThemeData(
    colorScheme: ColorScheme.fromSeed(
      seedColor: Couleurs.bleu,
      primary: Couleurs.bleu,
      onPrimary: Colors.white,
      surface: Colors.white,
      onSurface: Couleurs.encre,
    ),
    scaffoldBackgroundColor: Colors.white,
  );
  final police = GoogleFonts.outfitTextTheme(
    base.textTheme,
  ).apply(bodyColor: Couleurs.encre, displayColor: Couleurs.encre);
  const e = Couleurs.encre;
  final libelle = outfit(fontSize: 15, fontWeight: FontWeight.w800);
  return base.copyWith(
    textTheme: police.copyWith(
      headlineSmall: outfit(
        fontSize: 20,
        fontWeight: FontWeight.w800,
        color: e,
        height: 1.1,
      ),
      titleLarge: outfit(
        fontSize: 16,
        fontWeight: FontWeight.w800,
        color: e,
        height: 1.15,
      ),
      titleMedium: outfit(fontSize: 15, fontWeight: FontWeight.w700, color: e),
      bodyLarge: outfit(fontSize: 14, color: e, height: 1.35),
      bodyMedium: outfit(fontSize: 14, color: e, height: 1.35),
      labelLarge: outfit(fontSize: 14, fontWeight: FontWeight.w700, color: e),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        minimumSize: const Size(64, 42),
        iconSize: 18,
        shape: const StadiumBorder(),
        textStyle: libelle,
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: Couleurs.brume,
      isDense: true,
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(14),
        borderSide: BorderSide.none,
      ),
    ),
    snackBarTheme: SnackBarThemeData(
      behavior: SnackBarBehavior.floating,
      backgroundColor: Couleurs.encre,
      contentTextStyle: outfit(
        fontSize: 16,
        fontWeight: FontWeight.w600,
        color: Colors.white,
      ),
    ),
  );
}
