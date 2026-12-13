import 'package:flutter/material.dart';

import 'core/models/place.dart';
import 'core/services/place_service.dart';

void main() {
  runApp(const GrailleMapApp());
}

class GrailleMapApp extends StatelessWidget {
  const GrailleMapApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'GrailleMap',
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFFC45C26)),
        useMaterial3: true,
      ),
      home: const PlacesPage(),
    );
  }
}

class PlacesPage extends StatefulWidget {
  const PlacesPage({super.key});

  @override
  State<PlacesPage> createState() => _PlacesPageState();
}

class _PlacesPageState extends State<PlacesPage> {
  final PlaceService _service = PlaceService();
  late Future<List<Place>> _placesFuture;

  @override
  void initState() {
    super.initState();
    _placesFuture = _service.listPlaces();
  }

  Future<void> _refresh() async {
    setState(() {
      _placesFuture = _service.listPlaces();
    });
    await _placesFuture;
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('GrailleMap')),
      body: RefreshIndicator(
        onRefresh: _refresh,
        child: FutureBuilder<List<Place>>(
          future: _placesFuture,
          builder: (context, snapshot) {
            if (snapshot.connectionState == ConnectionState.waiting) {
              return const Center(child: CircularProgressIndicator());
            }
            if (snapshot.hasError) {
              return ListView(
                children: [
                  const SizedBox(height: 120),
                  Center(
                    child: Padding(
                      padding: const EdgeInsets.all(24),
                      child: Text(
                        'API indisponible.\nLance Django sur :8000\n\n${snapshot.error}',
                        textAlign: TextAlign.center,
                      ),
                    ),
                  ),
                ],
              );
            }
            final places = snapshot.data ?? [];
            if (places.isEmpty) {
              return ListView(
                children: const [
                  SizedBox(height: 120),
                  Center(child: Text('Aucun lieu pour le moment.')),
                ],
              );
            }
            return ListView.separated(
              itemCount: places.length,
              separatorBuilder: (context, index) => const Divider(height: 1),
              itemBuilder: (context, index) {
                final place = places[index];
                return ListTile(
                  title: Text(place.name),
                  subtitle: Text(place.description.isEmpty
                      ? '${place.latitude}, ${place.longitude}'
                      : place.description),
                );
              },
            );
          },
        ),
      ),
    );
  }
}
