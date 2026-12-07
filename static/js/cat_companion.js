
document.addEventListener("DOMContentLoaded", function () {

    const companion = document.getElementById("floating-cat-companion");

    if (!companion) return;

    // Only animate the cat on the homepage
    if (!companion.classList.contains("walking-cat")) return;

    const cat = companion.querySelector(".floating-cat");

    let positionX = 0;
    let direction = 1;
    let previousTime = null;

    const speed = 65;

    function walk(timestamp) {

        if (previousTime === null) {
            previousTime = timestamp;
        }

        const elapsed = (timestamp - previousTime) / 1000;
        previousTime = timestamp;

        const maxX = Math.max(
            0,
            window.innerWidth - companion.offsetWidth
        );

        positionX += direction * speed * elapsed;

        if (positionX >= maxX) {
            positionX = maxX;
            direction = -1;
        }

        if (positionX <= 0) {
            positionX = 0;
            direction = 1;
        }

        companion.style.left = positionX + "px";

        if (cat) {
            cat.style.transform = direction === 1
                ? "scaleX(-1)"
                : "scaleX(1)";
        }

        requestAnimationFrame(walk);
    }

    requestAnimationFrame(walk);

});
