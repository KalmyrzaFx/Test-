// The products are written HERE, in the frontend.
// The browser does not ask any server. There is no database.

const products = [
  { id: 1, name: "The Little Prince", price: 450, description: "Antoine de Saint-Exupéry" },
  { id: 2, name: "Jamilia", price: 400, description: "Chingiz Aitmatov" },
  { id: 3, name: "The White Ship", price: 420, description: "Chingiz Aitmatov" },
  { id: 4, name: "Robinson Crusoe", price: 500, description: "Daniel Defoe" },
  { id: 5, name: "Around the World in Eighty Days", price: 480, description: "Jules Verne" },
  { id: 6, name: "The Old Man and the Sea", price: 380, description: "Ernest Hemingway" },
];

function showProducts() {
  const box = document.getElementById("products");
  for (const product of products) {
    const card = document.createElement("div");
    card.className = "card";

    const name = document.createElement("h3");
    name.textContent = product.name;
    const author = document.createElement("p");
    author.className = "author";
    author.textContent = product.description;
    const price = document.createElement("p");
    price.className = "price";
    price.textContent = product.price + " som";

    card.append(name, author, price);
    box.appendChild(card);
  }
}

showProducts();
