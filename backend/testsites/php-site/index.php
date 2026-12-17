<?php require '_layout.php';
$pages = [
 'home' => ['Cedar Valley Dental – Family dentistry', '<h1>Cedar Valley Dental</h1><p>Cedar Valley Dental is a family dental practice in Columbus, Ohio. We accept most PPO insurance plans and offer same-day emergency appointments.</p>'],
 'services' => ['Services – Cedar Valley Dental', '<h1>Services</h1><ul><li>Cleanings and exams: $120</li><li>Teeth whitening: $350</li><li>Invisalign consultation: free</li></ul><p><a href="index.php?page=whitening">More about whitening</a></p>'],
 'whitening' => ['Whitening – Cedar Valley Dental', '<h1>Teeth whitening</h1><p>In-office whitening takes 60 minutes and lightens teeth up to 8 shades. Results last 1 to 2 years. Not recommended for patients under 16.</p>'],
 'team' => ['Team – Cedar Valley Dental', '<h1>Our dentists</h1><p>Dr. Amelia Park (lead dentist) and Dr. Samuel Nguyen (orthodontics). Both are accepting new patients.</p>'],
 'contact' => ['Contact – Cedar Valley Dental', '<h1>Contact</h1><p>Phone 614-555-0177. 220 Maple Street, Columbus, Ohio. Open Tuesday to Saturday, 8 AM to 4 PM. Closed Sunday and Monday.</p>'],
];
$p = $_GET['page'] ?? 'home';
if (!isset($pages[$p])) { http_response_code(404); render('Not found', '<h1>404</h1><p>Page not found.</p>'); exit; }
render($pages[$p][0], $pages[$p][1]);
