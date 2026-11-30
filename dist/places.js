// Venue addresses and coordinates from CAMRA, with the Horniman location refined using OpenStreetMap. Walking lengths are rounded OSRM foot-route distances.
// The directions describe the pedestrian approaches between pub landmarks in each direction.
window.PUBS = [
  {id: 'anchor', name: 'The Anchor Bankside', lat: 51.5068, lon: -0.0931, alsoIn: ['Southwark'], area: 'Bankside', address: '34 Park Street, SE1 9EF'},
  {id: 'thameside', name: 'The Old Thameside Inn', lat: 51.50699, lon: -0.090624, alsoIn: ['Southwark'], area: 'Bankside', address: 'Pickfords Wharf, Clink Street, SE1 9DG'},
  {id: 'mudlark', name: 'The Mudlark', lat: 51.506466, lon: -0.088977, alsoIn: ['Southwark'], area: 'Bankside', address: 'Montague Close, SE1 9DA'},
  {id: 'george', name: 'The George Inn', lat: 51.50424, lon: -0.09002, alsoIn: ['Southwark'], area: 'Borough Market', address: '75–77 Borough High Street, SE1 1NH'},
  {id: 'grapes', name: 'The Bunch of Grapes', lat: 51.504954, lon: -0.089, alsoIn: ['Southwark'], area: 'London Bridge', address: '2 St Thomas Street, SE1 9RS'},
  {id: 'barrowboy', name: 'The Barrowboy & Banker', lat: 51.5062, lon: -0.0887, alsoIn: ['Southwark'], area: 'London Bridge', address: '6–8 Borough High Street, SE1 9QQ'},
  {id: 'horniman', name: 'The Horniman at Hay’s', lat: 51.506112, lon: -0.082921, alsoIn: ['Southwark'], area: 'Hay’s Galleria', address: 'Unit 26, Hay’s Galleria, Counter Street, SE1 2HD'},
  {id: 'shipwrights', name: 'The Shipwrights Arms', lat: 51.504622, lon: -0.08354, alsoIn: ['Southwark'], area: 'London Bridge', address: '88 Tooley Street, SE1 2TF'},
  {id: 'tap', name: 'The Anchor Tap', lat: 51.503602, lon: -0.076004, alsoIn: ['Southwark'], area: 'Shad Thames', address: '20 Horselydown Lane, SE1 2LN'},
  {id: 'dean', name: 'The Dean Swift', lat: 51.502929, lon: -0.075154, alsoIn: ['Southwark'], area: 'Shad Thames', address: '10 Gainsford Street, SE1 2NE'}
];
window.LEGS = [
  {a: 'anchor', b: 'thameside', meters: 210,
    forward: 'From the Anchor, take Bank End towards the river and turn right onto Clink Street. Walk past Winchester Palace to the Old Thameside Inn beside the Golden Hinde.',
    reverse: 'From the Golden Hinde, follow Clink Street west past the ruins of Winchester Palace. Beyond the railway arch, turn left at Bank End for the Anchor.'},
  {a: 'thameside', b: 'mudlark', meters: 205,
    forward: 'Pass the Golden Hinde towards Southwark Cathedral. Follow Cathedral Street around the cathedral onto Montague Close. The Mudlark stands before the bridge underpass.',
    reverse: 'Follow Montague Close away from the underpass, keeping Southwark Cathedral on your left. Turn towards the Golden Hinde and the Old Thameside Inn beside the ship.'},
  {a: 'mudlark', b: 'barrowboy', meters: 155,
    forward: 'Use the crossing on Montague Close, then head towards London Bridge. Climb Nancy’s Steps and turn away from the river for the Barrowboy & Banker.',
    reverse: 'Walk towards the bridge and descend Nancy’s Steps. Head towards the cathedral and use the crossing on Montague Close to reach the Mudlark.'},
  {a: 'george', b: 'grapes', meters: 180,
    forward: 'Walk out of the George’s courtyard and turn right towards London Bridge. Turn right again into St Thomas Street for the Bunch of Grapes.',
    reverse: 'Return to Borough High Street and turn left, away from London Bridge. Look for the George Inn archway on your left and walk through to the courtyard.'},
  {a: 'grapes', b: 'barrowboy', meters: 170,
    forward: 'Return to Borough High Street and head towards London Bridge. Use the marked crossing to reach the Barrowboy & Banker on the Borough Market side, just before the bridge.',
    reverse: 'Walk away from London Bridge along Borough High Street. Cross at the signals for St Thomas Street. The Bunch of Grapes stands just inside that street.'},
  {a: 'mudlark', b: 'horniman', meters: 530,
    forward: 'Go under London Bridge past Glaziers Hall and follow Tooley Street east. Turn into Hay’s Galleria and walk through to the river for the Horniman.',
    reverse: 'Walk through Hay’s Galleria away from the river. Turn right onto Tooley Street and follow signs for Southwark Cathedral under London Bridge. The Mudlark is just beyond Glaziers Hall.'},
  {a: 'horniman', b: 'shipwrights', meters: 260,
    forward: 'Leave the river through Hay’s Galleria. Cross Tooley Street at the pedestrian crossing and look for the Shipwrights Arms at the end of Bermondsey Street.',
    reverse: 'Cross Tooley Street towards Hay’s Galleria. Walk through the covered dock to the waterfront and look for the Horniman at the river end.'},
  {a: 'horniman', b: 'tap', meters: 630,
    forward: 'Follow the riverside with HMS Belfast on your left. Pass beneath Tower Bridge into Shad Thames, then turn right down Horselydown Lane to the Anchor Tap.',
    reverse: 'Head up Horselydown Lane towards the river. Turn left on Shad Thames, pass under Tower Bridge and follow the waterfront past HMS Belfast to the Horniman at Hay’s Galleria.'},
  {a: 'tap', b: 'dean', meters: 135,
    forward: 'Walk away from Shad Thames along Horselydown Lane and turn left into Gainsford Street. The Dean Swift is on the corner with Lafone Street.',
    reverse: 'Follow Gainsford Street west from the Dean Swift. Turn right into Horselydown Lane and look for the Anchor Tap on the way towards Shad Thames.'}
];
