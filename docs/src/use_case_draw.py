# Draws docs/use_case.png (UML use-case diagram) with matplotlib.
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Ellipse, Rectangle

fig, ax = plt.subplots(figsize=(16, 13))
ax.set_xlim(0, 16); ax.set_ylim(0, 13.5); ax.axis("off")
ax.add_patch(Rectangle((3.2, 0.4), 9.6, 12.6, fill=False, lw=1.8))
ax.text(8, 12.7, "Tulpar microfinance IS", ha="center", fontsize=15, weight="bold")

def actor(x, y, name):
    ax.add_patch(plt.Circle((x, y + 0.55), 0.18, fill=False, lw=1.6))
    ax.plot([x, x], [y + 0.37, y - 0.1], "k", lw=1.6)
    ax.plot([x - 0.3, x + 0.3], [y + 0.22, y + 0.22], "k", lw=1.6)
    ax.plot([x, x - 0.25], [y - 0.1, y - 0.5], "k", lw=1.6)
    ax.plot([x, x + 0.25], [y - 0.1, y - 0.5], "k", lw=1.6)
    ax.text(x, y - 0.8, name, ha="center", va="top", fontsize=11, weight="bold")
    return (x, y)

UC = {}
def uc(key, x, y, text, color="#E6F7F7", w=2.9):
    ax.add_patch(Ellipse((x, y), w, 0.78, facecolor=color, edgecolor="#0F6E78", lw=1.3))
    ax.text(x, y, text, ha="center", va="center", fontsize=9.3)
    UC[key] = (x, y)

L, M, R = 4.85, 8.15, 11.1
left = [("reg", "Register with face biometrics"), ("login", "Log in (JWT)"), ("reset", "Reset password by face"),
        ("apply", "Apply for a loan"), ("loans", "View loans and schedule"),
        ("pay", "Pay: card / PayPal /\nKaspi QR / WeChat"), ("payoff", "Early payoff"),
        ("profile", "View profile,\nedit phone / email"), ("support", "Write to support,\nread the dialog"),
        ("lang", "Switch language\nRU / KZ / EN / ZH"), ("tg", "Link Telegram,\nget notices")]
for i, (k, t) in enumerate(left):
    uc(k, L, 11.9 - i * 1.05, t)
right = [("slogin", "Employee log in"), ("approve", "Approve / reject\napplications"),
         ("search", "Search clients\n(name, ID, IIN, phone, email)"), ("answer", "Answer support tickets"),
         ("edit", "Edit client card\n(change history)"), ("stats", "View portfolio statistics"),
         ("delete", "Delete client /\nreset biometrics", )]
for i, (k, t) in enumerate(right):
    uc(k, R, 11.9 - i * 1.25, t, "#FFF4D6")
uc("face", M, 9.8, "Verify face\n(match + liveness turns)", "#E8F0FF", w=2.5)

client = actor(1.3, 10.0, "Client")
guest = actor(1.3, 3.2, "Guest\n(cannot log in)")
officer = actor(14.6, 10.0, "Credit officer")
admin = actor(14.6, 4.6, "Admin")
bot = actor(14.6, 1.0, "Telegram bot\n(external system)")

def link(a, k, side):
    x, y = UC[k]
    ax.plot([a[0] + (0.35 if side == "L" else -0.35), x + (-1.45 if side == "L" else 1.45)], [a[1] + 0.1, y],
            color="#444", lw=0.9)

for k in ["reg", "login", "apply", "loans", "pay", "payoff", "profile", "support", "lang", "tg"]:
    link(client, k, "L")
for k in ["reg", "reset", "support", "lang"]:
    link(guest, k, "L")
for k in ["slogin", "approve", "search", "answer", "edit", "stats"]:
    link(officer, k, "R")
link(admin, "delete", "R")
link(bot, "tg", "R") if False else None
# bot -> Link Telegram (long line along the bottom) and -> search (/find)
ax.plot([bot[0] - 0.35, L + 1.45], [bot[1] + 0.1, UC["tg"][1]], color="#444", lw=0.9)
ax.plot([bot[0] - 0.35, R + 1.45], [bot[1] + 0.1, UC["search"][1]], color="#444", lw=0.9, ls=(0, (1, 2)))
ax.text(13.0, 3.0, "/find for staff", fontsize=8, color="#444", rotation=72)

# Admin is a credit officer with more rights (generalization: hollow triangle at the parent)
ax.annotate("", xy=(14.6, 8.85), xytext=(14.6, 5.4),
            arrowprops=dict(arrowstyle="-|>", fc="white", ec="black", lw=1.4, mutation_scale=22))
ax.text(14.75, 7.1, "generalization", fontsize=8, rotation=90, va="center")

def include(k):
    x, y = UC[k]; fx, fy = UC["face"]
    sx = x + 1.45
    ax.annotate("", xy=(fx - 1.25, fy), xytext=(sx, y),
                arrowprops=dict(arrowstyle="->", ls="--", color="#1F4FB5", lw=1.1))
    ax.text(sx + 0.15, y + 0.12, "«include»", fontsize=8, color="#1F4FB5", ha="left")
for k in ["reg", "reset", "apply"]:
    include(k)

ax.text(8, 0.1, "Admin can do everything a credit officer can, plus delete a client and reset biometrics.",
        ha="center", fontsize=9, style="italic")
plt.savefig("../use_case.png", dpi=130, bbox_inches="tight", facecolor="white")
