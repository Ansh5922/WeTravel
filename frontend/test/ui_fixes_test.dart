import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/core/di/service_locator.dart';
import 'package:frontend/features/auth/presentation/bloc/auth_bloc.dart';
import 'package:frontend/features/friends/presentation/bloc/friend_bloc.dart';
import 'package:frontend/features/home/domain/entities/home_trip.dart';
import 'package:frontend/features/home/presentation/widgets/avatar_stack.dart';
import 'package:frontend/features/home/presentation/widgets/home_sticky_top_bar.dart';
import 'package:frontend/features/home/presentation/widgets/home_trip_card.dart';
import 'package:frontend/features/inbox/presentation/bloc/inbox_bloc.dart';
import 'package:frontend/features/profile/presentation/bloc/profile_bloc.dart';
import 'package:frontend/features/trip_details/presentation/widgets/workspace_widgets.dart';
import 'package:frontend/features/trips/domain/entities/trip_entity.dart';

void main() {
  group('BuddyProfileSheet Health & Sensitivities display', () {
    final trip = TripEntity(
      id: 'trip_1',
      name: 'Goa',
      createdBy: 'usr_1',
      status: 'planning',
      members: const [],
      createdAt: DateTime(2026, 11, 20),
    );

    testWidgets('shows None when all health and climate flags are false', (tester) async {
      const member = TripGroupMemberEntity(
        id: 'm_1',
        userId: 'usr_1',
        role: 'admin',
        email: 'aman@example.com',
        username: 'amanmeena',
        fullName: 'Aman Meena',
        healthConstraints: {
          'walking_limits': false,
          'vertigo_heights': false,
          'respiratory_asthma': false,
        },
        climateSensitivities: {
          'high_altitude': false,
          'high_humidity': false,
          'cold_sensitive': false,
        },
      );

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: BuddyProfileSheet(
              member: member,
              trip: trip,
              currentUserId: 'usr_1',
              isFriend: false,
              onAddFriend: () {},
            ),
          ),
        ),
      );

      expect(find.text('Health & Sensitivities'), findsOneWidget);
      expect(find.text('None'), findsOneWidget);
      expect(find.textContaining('walking limits: false'), findsNothing);
      expect(find.textContaining('{'), findsNothing);
    });

    testWidgets('shows formatted labels only for active true conditions', (tester) async {
      const member = TripGroupMemberEntity(
        id: 'm_2',
        userId: 'usr_2',
        role: 'member',
        email: 'rashi@example.com',
        username: 'rashi',
        fullName: 'Rashi',
        healthConstraints: {
          'walking_limits': true,
          'vertigo_heights': false,
        },
        climateSensitivities: {
          'high_altitude': true,
          'cold_sensitive': false,
        },
      );

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: BuddyProfileSheet(
              member: member,
              trip: trip,
              currentUserId: 'usr_1',
              isFriend: true,
              onAddFriend: () {},
            ),
          ),
        ),
      );

      expect(find.text('Walking Limits'), findsOneWidget);
      expect(find.text('High Altitude'), findsOneWidget);
      expect(find.text('Vertigo / Heights'), findsNothing);
      expect(find.text('None'), findsNothing);
    });
  });

  group('HomeStickyTopBar notification dot', () {
    testWidgets('hides dot when there are no notifications and shows when active', (tester) async {
      final authBloc = ServiceLocator.createAuthBloc();
      final profileBloc = ServiceLocator.createProfileBloc();
      final inboxBloc = ServiceLocator.createInboxBloc();
      final friendBloc = ServiceLocator.createFriendBloc();

      addTearDown(() async {
        await authBloc.close();
        await profileBloc.close();
        await inboxBloc.close();
        await friendBloc.close();
      });

      Widget wrapBar(Widget child) {
        return MultiBlocProvider(
          providers: [
            BlocProvider<AuthBloc>.value(value: authBloc),
            BlocProvider<ProfileBloc>.value(value: profileBloc),
            BlocProvider<InboxBloc>.value(value: inboxBloc),
            BlocProvider<FriendBloc>.value(value: friendBloc),
          ],
          child: MaterialApp(home: Scaffold(body: child)),
        );
      }

      bool hasOrangeDot() {
        final containers = tester.widgetList<Container>(find.byType(Container));
        return containers.any((c) {
          final dec = c.decoration;
          return dec is BoxDecoration &&
              dec.shape == BoxShape.circle &&
              dec.color == const Color(0xFFF59E0B);
        });
      }

      await tester.pumpWidget(wrapBar(const HomeStickyTopBar(scrollOffset: 0)));
      expect(hasOrangeDot(), isFalse);

      await tester.pumpWidget(
        wrapBar(const HomeStickyTopBar(scrollOffset: 0, hasNotifications: true)),
      );
      expect(hasOrangeDot(), isTrue);
    });
  });

  group('HomeTripCard member avatars', () {
    testWidgets('renders member initials instead of hardcoded stock avatars when avatarUrl is null', (tester) async {
      const trip = HomeTripEntity(
        id: 'trip_1',
        title: 'Andaman',
        status: 'planning',
        statusLabel: 'Planning',
        dateText: '20 – 23 Nov 2026',
        memberCount: 1,
        location: 'Popular Destination',
        members: [
          HomeTripMemberEntity(
            id: 'm1',
            userId: 'u1',
            role: 'admin',
            username: 'amanmeena',
            fullName: 'Aman Meena',
            avatarUrl: null,
          ),
        ],
      );

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: HomeTripCard.fromEntity(trip: trip),
          ),
        ),
      );

      expect(find.byType(AvatarStack), findsOneWidget);
      expect(find.text('A'), findsOneWidget);
    });
  });
}
