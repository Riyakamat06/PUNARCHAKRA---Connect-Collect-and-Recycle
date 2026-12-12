/**
 * testPolyfills.js  -  Engine 4 (Testing and Validation)  -  fills a gap in the test browser.
 *
 * WHAT THIS FILE DOES
 *   Jest runs the tests in a pretend browser (jsdom). That pretend browser has no
 *   TextEncoder and TextDecoder, but react-router needs them when it is loaded.
 *   Node itself has both tools, so this file copies them into the pretend browser.
 *
 * HOW IT IS USED
 *   The router tests import this file FIRST, before react-router-dom.
 *   The name does not end in .test.js, so Jest does not run it as a test.
 */

// Import the two text tools that Node already has.
import { TextEncoder, TextDecoder } from "util";

// Give the pretend browser the missing TextEncoder.
global.TextEncoder = TextEncoder;
// Give the pretend browser the missing TextDecoder.
global.TextDecoder = TextDecoder;
