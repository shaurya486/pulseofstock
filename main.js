var ticker="";
function analyze() {
    ticker = document.getElementById("ticker").value;


    // Simulate an API call
   document.getElementById("loading").style.display = "block";
        document.getElementById("result").style.display = "block";
        document.getElementById("loading").innerText = document.getElementById("ticker").value * 5;
        document.getElementById("result").src = "shaurya.png";
}