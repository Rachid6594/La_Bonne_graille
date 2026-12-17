import 'package:flutter/widgets.dart';

import 'auth_api.dart';
import 'categories_api.dart';
import 'client.dart';
import 'friends_api.dart';
import 'map_api.dart';
import 'messages_api.dart';
import 'offers_api.dart';
import 'places_api.dart';
import 'reports_api.dart';
import 'reviews_api.dart';
import 'session.dart';

/// Point d'entrée API pour l'app.
class Api {
  Api._(
    this.session,
    this.client,
    this.auth,
    this.places,
    this.categories,
    this.friends,
    this.offers,
    this.map,
    this.reports,
    this.reviews,
    this.messages,
  );

  final SessionApi session;
  final ApiClient client;
  final AuthApi auth;
  final PlacesApi places;
  final CategoriesApi categories;
  final FriendsApi friends;
  final OffersApi offers;
  final MapApi map;
  final ReportsApi reports;
  final ReviewsApi reviews;
  final MessagesApi messages;

  static Future<Api> ouvrir() async {
    final session = await SessionApi.ouvrir();
    final client = ApiClient(session);
    return Api._(
      session,
      client,
      AuthApi(client, session),
      PlacesApi(client),
      CategoriesApi(client),
      FriendsApi(client),
      OffersApi(client),
      MapApi(client),
      ReportsApi(client),
      ReviewsApi(client),
      MessagesApi(client),
    );
  }
}

class ApiScope extends InheritedWidget {
  const ApiScope({super.key, required this.api, required super.child});

  final Api api;

  static Api? maybeOf(BuildContext context) =>
      context.dependOnInheritedWidgetOfExactType<ApiScope>()?.api;

  static Api of(BuildContext context) => maybeOf(context)!;

  static Api? lire(BuildContext context) =>
      context.getInheritedWidgetOfExactType<ApiScope>()?.api;

  @override
  bool updateShouldNotify(ApiScope oldWidget) => api != oldWidget.api;
}
