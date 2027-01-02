from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from artisans.models import Artisan
from products.models import Category, Product

from .models import Cart, CartItem, Wishlist, WishlistItem


class WishlistTests(TestCase):
    def setUp(self):
        self.customer = User.objects.create_user(
            username="buyer",
            email="buyer@example.com",
            password="password123",
            role=User.Role.CUSTOMER,
        )
        self.artisan_user = User.objects.create_user(
            username="maker",
            email="maker@example.com",
            password="password123",
            role=User.Role.ARTISAN,
        )
        self.artisan = Artisan.objects.create(
            user=self.artisan_user,
            location="Jaipur",
            specialization="Pottery",
            biography="Handmade ceramic artist.",
            experience=5,
            verification_status=Artisan.VerificationStatus.APPROVED,
        )
        self.category = Category.objects.create(name="Pottery")
        self.product = Product.objects.create(
            artisan=self.artisan,
            category=self.category,
            name="Terracotta Vase",
            description="Handcrafted vase.",
            price=Decimal("500.00"),
            stock_quantity=5,
            status=Product.ProductStatus.APPROVED,
        )
        self.oos_product = Product.objects.create(
            artisan=self.artisan,
            category=self.category,
            name="Clay Lamp",
            description="Sold out lamp.",
            price=Decimal("250.00"),
            stock_quantity=0,
            status=Product.ProductStatus.APPROVED,
        )
        self.client.force_login(self.customer)

    def test_add_to_wishlist_and_no_duplicates(self):
        url = reverse("add_to_wishlist", args=[self.product.id])
        response = self.client.post(url)
        self.assertRedirects(response, reverse("product_detail", args=[self.product.id]))
        self.assertEqual(
            WishlistItem.objects.filter(
                wishlist__user=self.customer, product=self.product
            ).count(),
            1,
        )

        # Adding again should not create a duplicate
        self.client.post(url)
        self.assertEqual(
            WishlistItem.objects.filter(
                wishlist__user=self.customer, product=self.product
            ).count(),
            1,
        )

    def test_remove_from_cart_moves_item_to_wishlist(self):
        cart = Cart.objects.create(user=self.customer)
        cart_item = CartItem.objects.create(cart=cart, product=self.product, quantity=2)

        response = self.client.post(reverse("remove_cart_item", args=[cart_item.id]))
        self.assertRedirects(response, reverse("cart_detail"))
        self.assertFalse(CartItem.objects.filter(id=cart_item.id).exists())
        self.assertTrue(
            WishlistItem.objects.filter(
                wishlist__user=self.customer, product=self.product
            ).exists()
        )

    def test_add_out_of_stock_product_to_cart_moves_to_wishlist(self):
        response = self.client.post(reverse("add_to_cart", args=[self.oos_product.id]))
        self.assertRedirects(
            response, reverse("product_detail", args=[self.oos_product.id])
        )
        self.assertFalse(
            CartItem.objects.filter(
                cart__user=self.customer, product=self.oos_product
            ).exists()
        )
        self.assertTrue(
            WishlistItem.objects.filter(
                wishlist__user=self.customer, product=self.oos_product
            ).exists()
        )

    def test_cart_detail_moves_out_of_stock_items_to_wishlist(self):
        cart = Cart.objects.create(user=self.customer)
        CartItem.objects.create(cart=cart, product=self.oos_product, quantity=1)
        CartItem.objects.create(cart=cart, product=self.product, quantity=1)

        response = self.client.get(reverse("cart_detail"))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(CartItem.objects.filter(cart=cart, product=self.oos_product).exists())
        self.assertTrue(CartItem.objects.filter(cart=cart, product=self.product).exists())
        self.assertTrue(
            WishlistItem.objects.filter(
                wishlist__user=self.customer, product=self.oos_product
            ).exists()
        )

    def test_update_out_of_stock_cart_item_moves_to_wishlist(self):
        cart = Cart.objects.create(user=self.customer)
        cart_item = CartItem.objects.create(
            cart=cart, product=self.oos_product, quantity=1
        )

        response = self.client.post(
            reverse("update_cart_item", args=[cart_item.id]), {"quantity": 2}
        )
        self.assertRedirects(response, reverse("cart_detail"))
        self.assertFalse(CartItem.objects.filter(id=cart_item.id).exists())
        self.assertTrue(
            WishlistItem.objects.filter(
                wishlist__user=self.customer, product=self.oos_product
            ).exists()
        )

    def test_checkout_moves_out_of_stock_item_to_wishlist(self):
        cart = Cart.objects.create(user=self.customer)
        CartItem.objects.create(cart=cart, product=self.oos_product, quantity=1)

        response = self.client.post(
            reverse("checkout"),
            {
                "full_name": "Test Buyer",
                "phone_number": "9876543210",
                "address": "123 Craft Street",
                "city": "Jaipur",
                "state": "Rajasthan",
                "postal_code": "302001",
            },
        )
        self.assertRedirects(response, reverse("cart_detail"))
        self.assertFalse(CartItem.objects.filter(cart=cart, product=self.oos_product).exists())
        self.assertTrue(
            WishlistItem.objects.filter(
                wishlist__user=self.customer, product=self.oos_product
            ).exists()
        )

    def test_move_wishlist_item_to_cart_and_block_oos(self):
        wishlist = Wishlist.objects.create(user=self.customer)
        in_stock_item = WishlistItem.objects.create(
            wishlist=wishlist, product=self.product
        )
        oos_item = WishlistItem.objects.create(
            wishlist=wishlist, product=self.oos_product
        )

        # In-stock item moves to cart and is removed from wishlist
        response = self.client.post(reverse("move_to_cart", args=[in_stock_item.id]))
        self.assertRedirects(response, reverse("cart_detail"))
        self.assertFalse(WishlistItem.objects.filter(id=in_stock_item.id).exists())
        self.assertTrue(
            CartItem.objects.filter(cart__user=self.customer, product=self.product).exists()
        )

        # Out-of-stock item stays in wishlist
        response = self.client.post(reverse("move_to_cart", args=[oos_item.id]))
        self.assertRedirects(response, reverse("wishlist_detail"))
        self.assertTrue(WishlistItem.objects.filter(id=oos_item.id).exists())

    def test_remove_from_wishlist(self):
        wishlist = Wishlist.objects.create(user=self.customer)
        item = WishlistItem.objects.create(wishlist=wishlist, product=self.product)

        response = self.client.post(reverse("remove_from_wishlist", args=[item.id]))
        self.assertRedirects(response, reverse("wishlist_detail"))
        self.assertFalse(WishlistItem.objects.filter(id=item.id).exists())

    def test_product_pages_show_cart_and_wishlist_options(self):
        list_resp = self.client.get(reverse("product_list"))
        self.assertEqual(list_resp.status_code, 200)
        self.assertContains(list_resp, "Add to Cart")
        self.assertContains(list_resp, "Add to Wishlist")

        detail_resp = self.client.get(reverse("product_detail", args=[self.product.id]))
        self.assertEqual(detail_resp.status_code, 200)
        self.assertContains(detail_resp, "Add to Cart")
        self.assertContains(detail_resp, "Add to Wishlist")

        oos_detail_resp = self.client.get(
            reverse("product_detail", args=[self.oos_product.id])
        )
        self.assertEqual(oos_detail_resp.status_code, 200)
        self.assertContains(oos_detail_resp, "disabled")
        self.assertContains(oos_detail_resp, "Add to Wishlist")

    def test_artisan_forbidden_from_wishlist(self):
        self.client.force_login(self.artisan_user)
        self.assertEqual(self.client.get(reverse("wishlist_detail")).status_code, 403)
        self.assertEqual(
            self.client.post(reverse("add_to_wishlist", args=[self.product.id])).status_code,
            403,
        )
