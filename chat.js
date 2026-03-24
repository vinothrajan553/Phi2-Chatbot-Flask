const chat = document.getElementById("chat");
const msg = document.getElementById("msg");

async function loadHistory() {
  let res = await fetch("/history");
  let data = await res.json();
  chat.innerHTML = "";
  data.forEach(m => {
    chat.innerHTML += `<p><b>${m.sender}:</b> ${m.message}</p>`;
  });
}

msg.addEventListener("keypress", async (e) => {
  if (e.key === "Enter" && msg.value.trim() !== "") {
    let text = msg.value;
    msg.value = "";

    await fetch("/send", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({message: text})
    });

    loadHistory();
  }
});

loadHistory();
