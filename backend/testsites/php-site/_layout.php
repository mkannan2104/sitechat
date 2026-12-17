<?php function render($title, $body) { ?>
<!DOCTYPE html><html><head><meta charset="utf-8"><title><?= htmlspecialchars($title) ?></title></head><body>
<nav><a href="index.php">Home</a> <a href="index.php?page=services">Services</a> <a href="index.php?page=team">Team</a> <a href="index.php?page=contact&amp;utm_source=nav">Contact</a></nav>
<main><?= $body ?></main><footer>Cedar Valley Dental</footer></body></html>
<?php } ?>
