import { get, post, upload, list } from "./api";

export const getCategories = async () => list(await get("/categories"), "categories");
export const uploadPhoto = async (file) => (await upload(file)).path;
export const createListing = (body) => post("/listings", body);
export const myListings = async () => list(await get("/listings"), "listings");
export const getListing = async (id) => (await get(`/listings/${id}`)).listing;
export const getDealers = (id, profile) => get(`/listings/${id}/dealers?profile=${profile}`);
export const sendRequests = (id, body) => post(`/listings/${id}/requests`, body);