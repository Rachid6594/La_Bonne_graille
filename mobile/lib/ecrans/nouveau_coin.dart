import 'package:flutter/material.dart';
import 'package:latlong2/latlong.dart';

import '../depot.dart';
import '../modeles.dart';
import '../theme.dart';

/// Feuille d'ajout d'un coin à [position]. Renvoie le coin créé, ou null.
Future<Coin?> ajouterCoin(
  BuildContext context, {
  required Univers univers,
  required LatLng position,
}) => showModalBottomSheet<Coin>(
  context: context,
  isScrollControlled: true,
  useSafeArea: true,
  backgroundColor: Colors.white,
  showDragHandle: true,
  builder: (_) => _Formulaire(univers: univers, position: position),
);

class _Formulaire extends StatefulWidget {
  const _Formulaire({required this.univers, required this.position});

  final Univers univers;
  final LatLng position;

  @override
  State<_Formulaire> createState() => _FormulaireState();
}

class _FormulaireState extends State<_Formulaire> {
  final _cle = GlobalKey<FormState>();
  final _nom = TextEditingController();
  final _quartier = TextEditingController();
  bool _envoi = false;

  @override
  void dispose() {
    _nom.dispose();
    _quartier.dispose();
    super.dispose();
  }

  Future<void> _valider() async {
    if (_envoi || !_cle.currentState!.validate()) return;
    setState(() => _envoi = true);
    final c = await Graille.lire(context).ajouterCoin(
      universId: widget.univers.id,
      nom: _nom.text,
      quartier: _quartier.text,
      position: widget.position,
    );
    if (mounted) Navigator.pop(context, c);
  }

  String? _requis(String? v) => (v ?? '').trim().isEmpty ? 'À remplir' : null;

  @override
  Widget build(BuildContext context) => SingleChildScrollView(
    padding: EdgeInsets.fromLTRB(
      20,
      0,
      20,
      16 +
          MediaQuery.viewInsetsOf(context).bottom +
          MediaQuery.paddingOf(context).bottom,
    ),
    child: Form(
      key: _cle,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        mainAxisSize: MainAxisSize.min,
        children: [
          Text('Un nouveau coin ?', style: sticker(20)),
          const SizedBox(height: 6),
          const Text('Il sera placé au centre de la carte.'),
          const SizedBox(height: 10),
          TextFormField(
            controller: _nom,
            validator: _requis,
            textCapitalization: TextCapitalization.words,
            textInputAction: TextInputAction.next,
            decoration: const InputDecoration(labelText: 'Nom du coin'),
          ),
          const SizedBox(height: 12),
          TextFormField(
            controller: _quartier,
            validator: _requis,
            textCapitalization: TextCapitalization.words,
            onFieldSubmitted: (_) => _valider(),
            decoration: const InputDecoration(labelText: 'Quartier'),
          ),
          const SizedBox(height: 12),
          FilledButton(
            onPressed: _envoi ? null : _valider,
            child: const Text('Ajouter ce coin'),
          ),
        ],
      ),
    ),
  );
}
